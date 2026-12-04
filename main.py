"""NIFTY Smart Trade research API. No trade execution."""
import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote
from fastapi import Header, Request, FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse, JSONResponse
from indicators import analyze
from upstox import get_json
from live_quotes import router as live_router
from upstox_stream import router as stream_router, start_stream, stop_stream
from tick_candles import router as tick_candle_router
from early_monitor import router as early_router
from candle_quality import router as quality_router
from mtf_engine import build_timeframes
from history_backfill import backfill
from paper_tracker import router as paper_router
from paper_quotes import router as paper_quote_router
from paper_observations import router as paper_observation_router

app = FastAPI(title='NIFTY Smart Trade', version='0.4.0-integrated4')
app.include_router(live_router)
app.include_router(stream_router)
app.include_router(tick_candle_router)
app.include_router(early_router)
app.include_router(quality_router)
app.include_router(paper_router)
from storage_probe import router as storage_probe_router
app.include_router(storage_probe_router)
app.include_router(paper_quote_router)
app.include_router(paper_observation_router)
from r1_evidence_import import router as evidence_import_router
app.include_router(evidence_import_router)

@app.on_event('startup')
async def on_startup():
    await start_stream()
    from option_subscription import option_subscription
    await option_subscription.start()
    await candidate_refresh.start()
    await start_strategy_archive_r1()
    from strategy_prospective_r1 import collector
    if os.getenv("NST_PROSPECTIVE_ENABLED") == "1":
        collector.start(option_subscription.snapshot, candidate_refresh)

@app.on_event('shutdown')
async def on_shutdown():
    from strategy_archive_r1 import archive
    from strategy_prospective_r1 import collector
    await collector.stop()
    await archive.stop()
    await candidate_refresh.stop()
    await stop_stream()
    from option_subscription import option_subscription
    await option_subscription.stop()
KEY = 'NSE_INDEX|Nifty 50'

def recent_completed_sessions(today=None, count=4):
    """Last completed eligible weekdays in exchange local time, excluding today.

    Calendar exclusions are only verified closed days. A date's actual broker
    session must still be validated from returned candles before acceptance.
    """
    from zoneinfo import ZoneInfo
    from history_backfill import session_dates
    from nse_calendar_2026 import session_status
    today = today or datetime.now(ZoneInfo('Asia/Kolkata')).date()
    candidates = session_dates(today, max(count + 12, 20))
    eligible = [d for d in candidates if session_status(d)['status'] == 'NOT_LISTED_AS_HOLIDAY_SESSION_UNVERIFIED']
    return tuple(eligible[-count:])

@app.get('/', response_class=HTMLResponse)
def home():
    html = Path(__file__).with_name('dashboard.html').read_text(encoding='utf-8')
    panel = Path(__file__).with_name('strategy45_panel.html').read_text(encoding='utf-8')
    from strategy46_ui import compose
    return HTMLResponse(compose(html, panel), headers={'Cache-Control':'no-store'})

@app.get('/health')
def health():
    return {'status':'ok','version':app.version,'project':'NIFTY Smart Trade','mode':'research_only',
            'token_configured':bool(os.getenv('UPSTOX_ACCESS_TOKEN','').strip()),
            'automatic_trading':False,
            'diagnostics_route_registered': any(getattr(r, 'path', None) == '/api/upstox-cache-status' for r in app.routes),
            'openapi_version_matches': app.version == '0.4.0-integrated4',
            'live_quote_mode':'WebSocket V3 bridge + REST fallback'}

@app.get('/api/upstox-cache-status')
def upstox_cache_status():
    from upstox import cache_diagnostics
    return cache_diagnostics()

@app.get('/api/instruments/config')
def instrument_config():
    return {'nifty_instrument_key':os.getenv('NIFTY_INSTRUMENT_KEY',KEY)}

def parse_candles(data):
    result=[]
    for x in data.get('data',{}).get('candles',[]):
        if len(x)<5:continue
        try:o,h,l,c=map(float,x[1:5])
        except (ValueError,TypeError):continue
        if h<max(o,c) or l>min(o,c) or h<=0 or l<=0:continue
        result.append({'timestamp':x[0],'open':o,'high':h,'low':l,'close':c,'volume':x[5] if len(x)>5 else None})
    result.sort(key=lambda x:x['timestamp'])
    return result

def completed_candles(candles,interval):
    now=datetime.now(timezone.utc)
    result=[]
    for candle in candles:
        try:
            ts=datetime.fromisoformat(candle['timestamp'].replace('Z','+00:00'))
            if ts.tzinfo and ts.astimezone(timezone.utc)+timedelta(minutes=interval)<=now:result.append(candle)
        except (ValueError,TypeError,KeyError):continue
    return result

async def fetch_candles(interval,trading_date=None):
    if interval not in (1,3,5,10,15,30):raise HTTPException(400,'Unsupported interval')
    key=os.getenv('NIFTY_INSTRUMENT_KEY',KEY); encoded=quote(key,safe='')
    if trading_date:
        d=trading_date.isoformat();path=f'/v3/historical-candle/{encoded}/minutes/{interval}/{d}/{d}'
    else:path=f'/v3/historical-candle/intraday/{encoded}/minutes/{interval}'
    payload=await get_json(path)
    return {'instrument_key':key,'interval':interval,'trading_date':str(trading_date) if trading_date else None,
            'candles':parse_candles(payload),'source':'historical' if trading_date else 'intraday'}

@app.get('/api/candles')
async def candles(interval:int=Query(5),trading_date:date|None=None):
    return await fetch_candles(interval,trading_date)

@app.get('/api/analysis')
async def analysis(interval:int=Query(5),trading_date:date|None=None):
    payload=await fetch_candles(interval,trading_date)
    bars=completed_candles(payload['candles'],interval)
    return {'interval_minutes':interval,'source':payload['source'],'last_candle_time':bars[-1]['timestamp'] if bars else None,**analyze(bars)}

@app.get('/api/overview')
async def overview(trading_date:date|None=None):
    out={}
    for interval in (5,15):
        payload=await fetch_candles(interval,trading_date)
        bars=completed_candles(payload['candles'],interval)
        out[str(interval)]={'candles':bars[-120:],'analysis':analyze(bars)}
    return {'mode':'research_only','decision':'NO_TRADE','trading_ready':False,
            'source':'historical' if trading_date else 'intraday',
            'trading_date':str(trading_date) if trading_date else None,'timeframes':out}

@app.get('/api/mtf-observation')
async def mtf_observation():
    payload = await fetch_candles(1)
    result = build_timeframes(payload['candles'])
    return {'instrument_key':payload['instrument_key'], **result}

@app.get('/api/intelligence-observation')
async def intelligence_observation():
    from intelligence import inspect
    payload = await fetch_candles(1)
    result = inspect(payload['candles'])
    result['instrument_key'] = payload['instrument_key']
    return result

@app.get('/api/mtf-summary')
async def mtf_summary():
    """Compact, read-only diagnostic. Does not authorize a trading signal."""
    payload = await fetch_candles(1)
    result = build_timeframes(payload['candles'])
    return summarize_mtf(result, payload['instrument_key'])


def summarize_mtf(result, instrument_key):
    from datetime import datetime, timezone
    summary = {}
    for period in ('1', '5', '15'):
        entry = result['timeframes'][period]
        bars = entry['candles']
        last = bars[-1]['timestamp'] if bars else None
        # Freshness is measured against the latest closed candle's END, not its start.
        age = None
        if last:
            end = datetime.fromisoformat(last.replace('Z', '+00:00'))
            age = max(0, int((datetime.now(timezone.utc) - end).total_seconds() - int(period) * 60))
        summary[period] = {
            'complete_count': entry['complete_count'],
            'incomplete_groups_excluded': entry['incomplete_groups_excluded'],
            'last_closed': last,
            'age_seconds': age,
            'trend_observation': entry['trend_observation'],
            'analysis': entry['analysis'],
            'indicator_ready': {key: entry['analysis'].get(key) is not None for key in ('ema9','ema21','ema50','rsi14','macd_line','macd_signal','macd_histogram','atr14')},
        }
    return {'instrument_key':instrument_key, 'timeframes':summary,
            'quality':result['quality'], 'source':result['source'],
            'independently_reconciled':False, 'persistence_enabled':False,
            'research_only':True, 'decision':'NO_TRADE', 'signal_enabled':False}


@app.get('/api/indicator-continuity-readiness')
async def indicator_continuity_readiness(previous_sessions:int=Query(4,ge=1,le=5)):
    """Multi-session indicator diagnostics; never authorizes CE/PE signals."""
    from continuity_readiness import summarize_continuity
    result=await backfill(fetch_candles,previous=previous_sessions)
    return summarize_continuity(result)

@app.get('/api/history-readiness')
async def history_readiness(previous_sessions:int=Query(4,ge=1,le=5)):
    """Bounded historical backfill diagnostic; may require Upstox historical permissions."""
    result = await backfill(fetch_candles, previous=previous_sessions)
    return {'instrument_key':result['instrument_key'], 'sessions':result['sessions'],
            'history_sessions_complete':result['history_sessions_complete'],
            'history_sessions_requested':result['history_sessions_requested'],
            'verified_closed_dates_skipped':result['verified_closed_dates_skipped'],
            'missing_sessions':result['missing_sessions'],
            'history_repair_status':result['history_repair_status'],
            'backfill_complete':result['backfill_complete'],
            'timeframes':{period:{'complete_count':entry['complete_count'],
                 'last_closed':entry['candles'][-1]['timestamp'] if entry['candles'] else None,
                 'trend_observation':entry['trend_observation'],
                 'analysis':entry['analysis'],'indicator_ready':entry['indicator_ready']}
                 for period,entry in result['timeframes'].items()},
            'quality':result['quality'], 'persistence_enabled':result['persistence_enabled'],
            'persistence_mode':result['persistence_mode'],
            'persistence_durable':result['persistence_durable'],
            'independently_reconciled':False,'research_only':True,
            'decision':'NO_TRADE','signal_enabled':False}

def _valid_expiries(rows, today):
    """Only trust broker-listed, non-expired option-contract dates."""
    if not isinstance(rows, list):
        raise HTTPException(502, 'Unexpected broker option-contract format')
    dates = set()
    for row in rows:
        if not isinstance(row, dict):
            continue
        try:
            expiry = date.fromisoformat(str(row.get('expiry') or row.get('expiry_date')))
        except (TypeError, ValueError):
            continue
        if expiry >= today:
            dates.add(expiry)
    return sorted(dates)

@app.get('/api/available-expiries')
async def available_expiries():
    """Broker contract discovery; never estimate expiry using a weekday rule."""
    key = os.getenv('NIFTY_INSTRUMENT_KEY', KEY)
    payload = await get_json('/v2/option/contract', {'instrument_key': key})
    expiries = _valid_expiries(payload.get('data'), datetime.now(timezone(timedelta(hours=5,minutes=30))).date())
    return {'expiries': [d.isoformat() for d in expiries],
            'selected_expiry': expiries[0].isoformat() if expiries else None,
            'source': 'upstox_option_contracts', 'research_only': True}


def _reject_expired_expiry(expiry):
    today = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
    if expiry < today:
        raise HTTPException(400, 'Expired option expiry is not valid for live diagnostics')

@app.get('/api/option-chain')
async def option_chain(expiry_date:date):
    _reject_expired_expiry(expiry_date)
    return await get_json('/v2/option/chain',{'instrument_key':os.getenv('NIFTY_INSTRUMENT_KEY',KEY),'expiry_date':expiry_date.isoformat()})

def summarize_chain(rows):
    if not isinstance(rows,list):raise HTTPException(502,'Unexpected Upstox option-chain format')
    if not rows:return {'contracts':0,'spot':None,'atm_strike':None,'atm':[],
                        'total_call_oi':0,'total_put_oi':0,'aggregate_pcr':None,'warnings':['Empty option chain']}
    spot=next((r.get('underlying_spot_price') for r in rows if isinstance(r,dict) and isinstance(r.get('underlying_spot_price'),(int,float)) and r['underlying_spot_price']>0),None)
    eligible=[r for r in rows if isinstance(r,dict) and isinstance(r.get('strike_price'),(int,float))]
    if not eligible:raise HTTPException(502,'No valid strikes in option chain')
    nearest=min(eligible,key=lambda r:abs(r['strike_price']-spot)) if spot is not None else None
    near=sorted(eligible,key=lambda r:abs(r['strike_price']-spot))[:7] if spot is not None else []
    def side(row,key):
        d=row.get(key) or {};md=d.get('market_data') or {};gr=d.get('option_greeks') or {}
        bid=md.get('bid_price');ask=md.get('ask_price');vol=md.get('volume');oi=md.get('oi')
        spread=(ask-bid)/((ask+bid)/2)*100 if isinstance(bid,(int,float)) and isinstance(ask,(int,float)) and ask>0 and bid>0 and ask>=bid else None
        flags=[]
        if not isinstance(bid,(int,float)) or not isinstance(ask,(int,float)) or bid<=0 or ask<=0 or ask<bid:flags.append('INVALID_QUOTE')
        if not isinstance(vol,(int,float)) or vol<=0:flags.append('NO_VOLUME')
        if spread is not None and spread>3:flags.append('WIDE_SPREAD')
        return {'bid':bid,'ask':ask,'ltp':md.get('ltp'),'volume':vol,'oi':oi,'iv':gr.get('iv'),'delta':gr.get('delta'),
                'spread_pct':round(spread,2) if spread is not None else None,'flags':flags}
    call_oi=sum(max(0,(r.get('call_options') or {}).get('market_data',{}).get('oi') or 0) for r in eligible)
    put_oi=sum(max(0,(r.get('put_options') or {}).get('market_data',{}).get('oi') or 0) for r in eligible)
    return {'contracts':len(eligible),'spot':spot,'atm_strike':nearest['strike_price'] if nearest else None,
            'atm':[{'strike':r['strike_price'],'call':side(r,'call_options'),'put':side(r,'put_options')} for r in sorted(near,key=lambda x:x['strike_price'])],
            'total_call_oi':call_oi,'total_put_oi':put_oi,'aggregate_pcr':round(put_oi/call_oi,3) if call_oi>0 else None,
            'warnings':['Quotes may be stale outside trading hours','Aggregate PCR is not a directional signal']}

async def _warmup_mtf_diagnostics():
    """Fetch previous broker sessions plus today, fail closed on incomplete sources."""
    from mtf_warmup import build_warmup
    from zoneinfo import ZoneInfo
    now = datetime.now(timezone.utc)
    today = now.astimezone(ZoneInfo('Asia/Kolkata')).date()
    dates = recent_completed_sessions(today, count=3)
    sessions = []
    failures = []
    from zoneinfo import ZoneInfo
    ist = ZoneInfo('Asia/Kolkata')
    async def history(interval):
        if not dates:
            return []
        key = quote(os.getenv('NIFTY_INSTRUMENT_KEY', KEY), safe='')
        path = f'/v3/historical-candle/{key}/minutes/{interval}/{max(dates).isoformat()}/{min(dates).isoformat()}'
        rows = parse_candles(await get_json(path))
        allowed = set(dates)
        return [r for r in rows if datetime.fromisoformat(r['timestamp'].replace('Z','+00:00')).astimezone(ist).date() in allowed]
    previous = await history(1)
    for day in dates:
        sessions.append([r for r in previous if datetime.fromisoformat(r['timestamp'].replace('Z','+00:00')).astimezone(ist).date() == day])
    sessions.append((await fetch_candles(1))['candles'])
    direct = {}
    for interval in (5, 15):
        direct[interval] = await history(interval) + (await fetch_candles(interval))['candles']
    result = build_warmup(sessions, direct[5], direct[15], now=now)
    result['warmup']['requested_previous_sessions'] = [str(d) for d in dates]
    result['warmup']['fetch_failures'] = failures
    if failures:
        result['independently_reconciled'] = False
        result['quality']['quality_flags'] = list(dict.fromkeys(
            result['quality']['quality_flags'] + ['HISTORICAL_SOURCE_INCOMPLETE']))
    return result

@app.get('/api/trend-decision-diagnostics-r1')
async def trend_decision_diagnostics_r1():
    """On-demand, broker-fed trend/candle audit; no subscription mutation."""
    from trend_decision_r1 import build
    try:
        mtf = await _warmup_mtf_diagnostics()
        result = build(mtf)
        from readiness_r1 import BUILD
        result['readiness_build'] = BUILD
        result['version'] = app.version
        result['warmup'] = mtf.get('warmup')
        result['reconciliation'] = mtf.get('reconciliation')
        return result
    except Exception as exc:
        return {'version': app.version, 'research_only': True,
                'automatic_trading': False, 'decision': 'NO_TRADE',
                'signal_ready': False, 'status': 'TREND_EVIDENCE_UNAVAILABLE',
                'error_type': type(exc).__name__,
                'eligibility_blockers': ['TREND_EVIDENCE_UNAVAILABLE']}

@app.get('/api/manual-signal-diagnostics')
async def manual_signal_diagnostics(expiry_date: date | None = None):
    async with _candidate_lock:
        cached = _worker_snapshot() if expiry_date is None else None
        if cached is not None:
            return apply_freshness_gate(cached, candidate_refresh)
        if expiry_date is None and candidate_refresh.is_open():
            from upstox import cache_diagnostics
            remaining = cache_diagnostics()['cooldown_remaining_seconds']
            return {'research_only':True,'automatic_trading':False,'decision':'NO_TRADE','signal_ready':False,'observation_id':None,'failure_category':'UPSTREAM_COOLDOWN' if remaining else 'WORKER_EVIDENCE_PENDING','retry_after_seconds':remaining or None,'blockers':['LIVE_DIAGNOSTICS_UNAVAILABLE']}
        try:
            result = await _manual_signal_diagnostics(expiry_date, select_contract=False)
            return apply_freshness_gate(result, candidate_refresh)
        except Exception:
            # A failed read-only request must not clear the worker-owned subscription.
            raise


_latest_worker_diagnostic = None
_latest_worker_at = None

def _worker_snapshot():
    import time
    from copy import deepcopy
    if (candidate_refresh.is_open() and _latest_worker_diagnostic is not None
            and _latest_worker_at is not None and 0 <= time.monotonic()-_latest_worker_at < 120):
        return deepcopy(_latest_worker_diagnostic)
    return None

async def _scheduled_candidate_observation():
    global _latest_worker_diagnostic, _latest_worker_at
    from option_subscription import option_subscription
    async with _candidate_lock:
        try:
            result = await _manual_signal_diagnostics()
            from uuid import uuid4
            result['observation_id'] = uuid4().hex
            _latest_worker_diagnostic = result
            _latest_worker_at = __import__("time").monotonic()
            return result
        except BaseException:
            _latest_worker_diagnostic = None
            _latest_worker_at = None
            option_subscription.select(None)
            raise


async def _manual_signal_diagnostics(expiry_date: date | None = None, *, select_contract: bool = True):
    """Broker-fed read-only diagnostic; never authorizes an order."""
    from manual_signal_engine import assess
    from option_subscription import option_subscription
    if expiry_date is None:
        discovered = await available_expiries()
        if not discovered['selected_expiry']:
            raise HTTPException(503, 'No valid broker-listed option expiry available')
        expiry_date = date.fromisoformat(discovered['selected_expiry'])
    _reject_expired_expiry(expiry_date)
    mtf = await _warmup_mtf_diagnostics()
    chain = await option_chain(expiry_date)
    result = assess(mtf, chain.get('data'), expiry_date)
    result['version'] = app.version
    from strategy41_r1 import chain_evidence
    result['strategy41_chain'] = chain_evidence(chain.get('data'), result.get('candidate_side'), result.get('strike'), expiry_date)
    from readiness_r1 import BUILD, candle_freshness
    freshness = candle_freshness(mtf)
    result['readiness_build'] = BUILD
    result['candle_freshness'] = freshness
    from strategy48_r1 import coverage
    result['strategy48_coverage'] = coverage(mtf, datetime.now(timezone.utc))
    result['blockers'] = list(dict.fromkeys([*result['blockers'], *freshness['blockers']]))
    if not freshness['gate_passed']:
        result.update(candidate_side=None, strike=None, indicative_scenario=None, quote_diagnostics=None, frozen_policy_observation=None)
    from r1_live_context import observe, anchors
    observation_time = datetime.now(timezone.utc)
    # Use the actual closed index snapshot, not the later network completion minute.
    from datetime import timedelta
    closed_rows = mtf.get('timeframes', {}).get('1', {}).get('candles', [])
    if closed_rows:
        closed_at = datetime.fromisoformat(closed_rows[-1]['timestamp'].replace('Z', '+00:00')) + timedelta(minutes=1)
        if timedelta(0) <= observation_time - closed_at < timedelta(minutes=2):
            observation_time = closed_at
    result['index_filter_observation'] = observe(mtf, result.get('candidate_side'), observation_time)
    try:
        result['event_anchor_candidates'] = anchors(mtf, result.get('candidate_side'), observation_time)
    except (ValueError, TypeError, KeyError, AttributeError, IndexError):
        result['event_anchor_candidates'] = []
    result['warmup'] = mtf.get('warmup')
    result['reconciliation'] = mtf.get('reconciliation')
    # Only the scheduled candidate worker owns the shared WebSocket selection.
    # A read-only diagnostics GET must not switch the active contract or clear
    # live depth evidence while the worker is publishing another candidate.
    # Resolve read-only identity too; only the worker may mutate the subscription.
    from option_subscription import resolve_contract
    if result.get('candidate_side') and result.get('strike') is not None:
        try:
            contracts = await get_json('/v2/option/contract',
                {'instrument_key': os.getenv('NIFTY_INSTRUMENT_KEY', KEY)})
            contract_key = resolve_contract(contracts.get('data'), expiry=expiry_date,
                strike=result['strike'], side=result['candidate_side'])
            result['strategy41_resolved_key'] = contract_key
            if select_contract:
                option_subscription.select(contract_key)
            result['premium_preview'] = None
            if contract_key and contract_key == option_subscription.snapshot().get('instrument_key') and result.get('parameters', {}).get('observed_ask'):
                from r1_live_premium import collect
                try:
                    result['premium_preview'] = await asyncio.wait_for(collect(get_json, contract_key,
                        result['candidate_side'], result['parameters']['observed_ask'], observation_time, result['event_anchor_candidates']), timeout=30)
                except Exception as exc:
                    result['premium_preview_error'] = type(exc).__name__
                    if isinstance(exc, ValueError) and str(exc) in {'INVALID_CONTRACT_KEY','INVALID_BAR_TIME','INSUFFICIENT_PREMIUM_HISTORY','PREMIUM_HISTORY_GAP','INVALID_OHLC','STALE_PREMIUM_HISTORY','zero volatility','invalid inputs or insufficient history'}:
                        result['premium_preview_error_code'] = str(exc)
        except Exception as exc:
            if select_contract:
                option_subscription.select(None)
            result['option_subscription_error_type'] = type(exc).__name__
    elif select_contract:
        option_subscription.select(None)
    result['option_subscription'] = option_subscription.snapshot()
    from r1_live_context import combine
    result['frozen_trigger_observation'] = combine(result)
    from r1_daily_limit import journal_observation
    result['frozen_trigger_observation']['daily_limit'] = journal_observation(observation_time)
    from strategy40_r1 import observe as observe40
    result['strategy40_shadow'] = observe40(result)
    return result

import asyncio
from candidate_refresh import CandidateRefresh
from candidate_signal_gate import apply_freshness_gate
from option_subscription import option_subscription
_candidate_lock = asyncio.Lock()
candidate_refresh = CandidateRefresh(_scheduled_candidate_observation, lambda: option_subscription.select(None), timeout=90)

@app.get('/api/candidate-refresh-status')
def candidate_refresh_status():
    return candidate_refresh.snapshot()

@app.get('/api/auto-trade-plan')
async def auto_trade_plan():
    """Automatic broker expiry and candidate observation, strictly fail closed.

    Never fabricate a live ask, stop-loss, or target before signal certification.
    """
    diagnostic = await manual_signal_diagnostics()
    return {
        'version': app.version, 'research_only': True,
        'decision': 'NO_TRADE', 'signal_ready': False,
        'candidate_side': diagnostic.get('candidate_side'),
        'observed_strike': diagnostic.get('strike'),
        'frozen_policy_observation': diagnostic.get('frozen_policy_observation'),
        'index_filter_observation': diagnostic.get('index_filter_observation'),
        'frozen_trigger_observation': diagnostic.get('frozen_trigger_observation'),
        'expiry': diagnostic.get('expiry'),
        'entry': None, 'stop_loss': None, 'target1': None,
        'target2': None, 'target3': None,
        'confidence': 'UNVERIFIED',
        'blockers': diagnostic.get('blockers', []),
        'candidate_freshness': diagnostic.get('candidate_freshness'),
        'explanation': diagnostic.get('explanation', 'Validation pending'),
        'parameters': diagnostic.get('parameters', {}),
    }

def _safe_broker_error(exc):
    """Expose bounded upstream diagnostics, never exception strings or credentials."""
    if isinstance(exc, HTTPException):
        detail = exc.detail
        if isinstance(detail, dict):
            code = detail.get('code')
            upstream_status = detail.get('upstream_http_status')
            retry_after = detail.get('retry_after_seconds')
        else:
            code, upstream_status, retry_after = None, None, None
        if not isinstance(code, str) or code not in {
            'UPSTREAM_COOLDOWN', 'UPSTREAM_RATE_LIMIT', 'UPSTREAM_ERROR'}:
            code = 'BROKER_REQUEST_UNAVAILABLE'
        result = {'error_type': 'HTTPException', 'http_status': exc.status_code,
                  'broker_error_code': code}
        if isinstance(upstream_status, int) and 400 <= upstream_status <= 599:
            result['upstream_http_status'] = upstream_status
        if isinstance(retry_after, int) and 0 < retry_after <= 900:
            result['retry_after_seconds'] = retry_after
        return result
    return {'error_type': type(exc).__name__, 'broker_error_code': 'UNEXPECTED_DIAGNOSTIC_ERROR'}


@app.get('/api/option-quote-readiness')
async def option_quote_readiness():
    """Read-only diagnostic with explicit failing stage and safe broker error details."""
    from paper_quotes import validate_chain_quote
    stage = 'candidate_observation'
    try:
        diagnostic = await manual_signal_diagnostics()
        side = diagnostic.get('candidate_side')
        strike = diagnostic.get('strike')
        expiry_value = diagnostic.get('expiry')
        if side not in ('CE', 'PE') or not isinstance(strike, (int, float)) or not expiry_value:
            return {'version': app.version, 'research_only': True, 'decision': 'NO_TRADE',
                    'quote_verified': False, 'stage': 'candidate_selection',
                    'candidate_side': side, 'observed_strike': strike,
                    'expiry': expiry_value, 'blockers': ['NO_VALIDATED_OPTION_CANDIDATE'],
                    'signal_blockers': diagnostic.get('blockers', [])}
        expiry_date = date.fromisoformat(str(expiry_value))
        # Reuse the exact option-chain snapshot assessed by the signal engine.
        # A second REST fetch could silently compare different market moments.
        quote = diagnostic.get('quote_diagnostics')
        if not isinstance(quote, dict):
            stage = 'option_chain_fetch'
            chain = await option_chain(expiry_date)
            stage = 'quote_validation'
            quote = validate_chain_quote(chain.get('data'), side, strike, expiry_date)
        else:
            stage = 'quote_validation'
        return {'version': app.version, 'research_only': True, 'decision': 'NO_TRADE',
                'quote_verified': False, 'stage': 'quote_validation',
                'candidate_side': side, 'observed_strike': strike,
                'expiry': expiry_value, 'quote': quote,
                'blockers': list(dict.fromkeys(quote.get('reasons', []) + diagnostic.get('blockers', []) + ['LIVE_END_TO_END_SIGNAL_CERTIFICATION_PENDING'])),
                'signal_blockers': diagnostic.get('blockers', [])}
    except Exception as exc:
        return {'version': app.version, 'research_only': True, 'decision': 'NO_TRADE',
                'quote_verified': False, 'stage': stage,
                **_safe_broker_error(exc),
                'blockers': ['BROKER_OPTION_QUOTE_EVIDENCE_UNAVAILABLE',
                             'LIVE_END_TO_END_SIGNAL_CERTIFICATION_PENDING']}

@app.get('/api/signal-readiness-audit')
async def signal_readiness_audit():
    """On-demand historical evidence audit; never authorizes trades.

    This is intentionally NOT called by the 60-second dashboard poll:
    historical broker requests can be expensive and rate limited.
    """
    try:
        evidence = await multi_session_continuity()
    except Exception as exc:
        # Do not expose broker credentials or exception messages.
        return {'version': app.version, 'research_only': True,
                'decision': 'NO_TRADE', 'signal_ready': False,
                'status': 'EVIDENCE_UNAVAILABLE',
                'error_type': type(exc).__name__,
                'blockers': ['HISTORICAL_EVIDENCE_UNAVAILABLE',
                             'LIVE_END_TO_END_SIGNAL_CERTIFICATION_PENDING']}
    reconciled = evidence.get('all_sessions_reconciled') is True
    continuity = evidence.get('indicator_continuity_verified') is True
    persisted = evidence.get('all_sessions_persisted') is True
    blockers = []
    if not reconciled:
        blockers.append('INDEPENDENT_HISTORY_RECONCILIATION_NOT_VERIFIED')
    if not continuity:
        blockers.append('INSUFFICIENT_MULTI_SESSION_WARMUP')
    if not persisted:
        blockers.append('DURABLE_HISTORY_NOT_VERIFIED')
    blockers.extend(['OPTION_QUOTE_FRESHNESS_UNVERIFIED',
                     'LIVE_END_TO_END_SIGNAL_CERTIFICATION_PENDING'])
    return {'version': app.version, 'research_only': True,
            'decision': 'NO_TRADE', 'signal_ready': False,
            'status': 'HISTORY_EVIDENCE_VERIFIED' if reconciled and continuity else 'ACTION_REQUIRED',
            'history': {
                'sessions_checked': evidence.get('session_count'),
                'session_dates': evidence.get('session_dates', []),
                'sessions_reconciled': evidence.get('complete_and_reconciled_count'),
                'independent_reconciliation_verified': reconciled,
                'indicator_continuity_verified': continuity,
                'durable_history_verified': persisted,
            }, 'blockers': blockers,
            'explanation': 'Historical checks are separate from live option quote and end-to-end signal certification. No trade authorized.'}


"""Merge independent historical evidence into a research-only diagnostic.

This is an on-demand snapshot, not a certification or trade authorization.
"""

HISTORY_FLAGS = frozenset({'INSUFFICIENT_MULTI_SESSION_WARMUP',
                           'INDEPENDENT_HISTORY_RECONCILIATION_NOT_VERIFIED'})


def _merge_readiness(plan, audit):
    result = dict(plan)
    history = audit.get('history') if isinstance(audit, dict) else None
    history = history if isinstance(history, dict) else {}
    reconciled = history.get('independent_reconciliation_verified') is True
    continuity = history.get('indicator_continuity_verified') is True
    durable = history.get('durable_history_verified') is True
    blockers = [b for b in plan.get('blockers', []) if b not in HISTORY_FLAGS]
    if not continuity:
        blockers.append('INSUFFICIENT_MULTI_SESSION_WARMUP')
    if not reconciled:
        blockers.append('INDEPENDENT_HISTORY_RECONCILIATION_NOT_VERIFIED')
    if not durable:
        blockers.append('DURABLE_HISTORY_NOT_VERIFIED')
    if not (continuity and reconciled) and audit.get('status') == 'EVIDENCE_UNAVAILABLE':
        blockers.append('HISTORICAL_EVIDENCE_UNAVAILABLE')
    blockers.extend(['OPTION_QUOTE_FRESHNESS_UNVERIFIED',
                     'LIVE_END_TO_END_SIGNAL_CERTIFICATION_PENDING'])
    result['blockers'] = list(dict.fromkeys(blockers))
    result['historical_evidence'] = {
        'sessions_checked': history.get('sessions_checked'),
        'sessions_reconciled': history.get('sessions_reconciled'),
        'indicator_continuity_verified': continuity,
        'independent_reconciliation_verified': reconciled,
        'durable_history_verified': durable,
        'audit_status': audit.get('status'),
    }
    result.update(decision='NO_TRADE', signal_ready=False, entry=None,
                  stop_loss=None, target1=None, target2=None, target3=None,
                  confidence='UNVERIFIED', research_only=True)
    result['explanation'] = ('On-demand historical evidence combined with candidate observation. '
                             'Live quote provenance and end-to-end certification remain pending.')
    return result


@app.get('/api/combined-readiness')
async def combined_readiness():
    """On-demand merged historical and candidate diagnostics; never a trade signal.

    This endpoint performs historical broker calls and must not be polled every minute.
    """
    try:
        plan = await auto_trade_plan()
    except Exception as exc:
        plan = {'version': app.version, 'research_only': True,
                'decision': 'NO_TRADE', 'signal_ready': False,
                'blockers': ['CANDIDATE_OBSERVATION_UNAVAILABLE'],
                **_safe_broker_error(exc)}
    audit = await signal_readiness_audit()
    merged = _merge_readiness(plan, audit)
    merged['version'] = app.version
    return merged


@app.get('/api/option-diagnostics')
async def option_diagnostics(expiry_date:date):
    _reject_expired_expiry(expiry_date)
    payload=await option_chain(expiry_date)
    return {'expiry_date':expiry_date.isoformat(),'mode':'research_only','decision':'NO_TRADE',**summarize_chain(payload.get('data'))}


@app.get('/api/historical-reconciliation')
async def historical_reconciliation(trading_date: date | None = None):
    """Compare independent Upstox 5m/15m bars to 1m-derived bars, read-only.

    Without an explicit date this checks the current session only; it never
    interprets a missing historical date as a holiday or a successful repair.
    """
    from history_reconciliation import compare_broker_timeframes
    import asyncio
    one, five, fifteen = await asyncio.gather(
        fetch_candles(1, trading_date), fetch_candles(5, trading_date), fetch_candles(15, trading_date),
        return_exceptions=True)
    sources = {'1':one,'5':five,'15':fifteen}
    errors = {k:type(v).__name__ for k,v in sources.items() if isinstance(v,BaseException)}
    if errors:
        return {'status':'UNAVAILABLE','source_errors':errors,'independently_reconciled':False,
                'decision':'NO_TRADE','signal_ready':False,'research_only':True}
    return {'instrument_key':one['instrument_key'],'trading_date':str(trading_date) if trading_date else None,
            **compare_broker_timeframes(one['candles'],five['candles'],fifteen['candles'])}


@app.get('/api/history-recovery-gate')
async def history_recovery_gate(trading_date: date):
    """Fail-closed date-scoped historical recovery, never raise an upstream 500."""
    import asyncio
    from history_recovery_gate import inspect_day
    from history_sources import fetch_with_legacy, safe_error
    from nse_calendar_2026 import session_status
    calendar = session_status(trading_date)
    if calendar['status'] == 'VERIFIED_HOLIDAY':
        return {'trading_date':trading_date.isoformat(), 'status':'VERIFIED_MARKET_HOLIDAY',
                'market_calendar_verified':True, 'market_calendar':calendar,
                'one_minute_count':0, 'one_minute_complete':False,
                'broker_timeframes_reconciled':False, 'reconciliation':None,
                'quality_flags':[], 'history_persisted':False, 'signal_ready':False,
                'decision':'NO_TRADE','research_only':True,'automatic_trading':False,
                'sources':{},'excluded_from_expected_trading_sessions':True}
    if trading_date >= datetime.now().astimezone(__import__('zoneinfo').ZoneInfo('Asia/Kolkata')).date():
        raise HTTPException(422, 'Choose a completed historical session date')

    async def recover_interval(i):
        key = os.getenv('NIFTY_INSTRUMENT_KEY', KEY)
        primary_error = None
        try:
            primary = await fetch_candles(i, trading_date)
        except Exception as exc:
            primary_error = safe_error(exc)
            primary = {'instrument_key':key, 'interval':i, 'trading_date':trading_date.isoformat(),
                       'candles':[], 'source':'upstox_v3_historical'}
        result = await fetch_with_legacy(key, i, trading_date.isoformat(), parse_candles, primary)
        if primary_error:
            result['primary_error_type'] = primary_error['error_type']
            result['primary_error'] = primary_error
        return result

    sources = await asyncio.gather(*(recover_interval(i) for i in (1,5,15)), return_exceptions=True)
    errors = {str(i):type(r).__name__ for i,r in zip((1,5,15),sources) if isinstance(r,BaseException)}
    if errors:
        return {'trading_date':trading_date.isoformat(),'status':'UNAVAILABLE',
                'source_errors':errors,'market_calendar_verified':False,'history_persisted':False,
                'signal_ready':False,'decision':'NO_TRADE','research_only':True,'automatic_trading':False}
    try:
        result = inspect_day(trading_date, *(r['candles'] for r in sources))
    except Exception as exc:
        return {'trading_date':trading_date.isoformat(),'status':'UNAVAILABLE',
                'validation_error_type':type(exc).__name__,'market_calendar_verified':False,
                'history_persisted':False,'signal_ready':False,'decision':'NO_TRADE',
                'research_only':True,'automatic_trading':False}
    result['market_calendar'] = calendar
    result['sources'] = {str(i): {'source':r['source'],
        'primary_error_type':r.get('primary_error_type'),
        'fallback_attempted':r.get('fallback_attempted',False),
        'fallback_status':r.get('fallback_status'),
        'fallback_reason':r.get('fallback_reason'),
        'fallback_error_type':r.get('fallback_error_type'),
        'primary_error':r.get('primary_error'),
        'fallback_error':r.get('fallback_error')} for i,r in zip((1,5,15),sources)}
    return result


@app.get('/api/multi-session-continuity')
async def multi_session_continuity():
    """Read-only broker evidence for last four completed eligible sessions; fail closed."""
    import asyncio
    from history_recovery_gate import inspect_day
    from history_sources import fetch_with_legacy, safe_error
    from nse_calendar_2026 import session_status
    from history_backfill import db_path, load_day
    from continuity_validation import validate_indicator_continuity, safe_validation_error
    days = recent_completed_sessions()
    key = os.getenv('NIFTY_INSTRUMENT_KEY', KEY)
    async def one_day(day):
        calendar = session_status(day)
        if calendar['status'] != 'NOT_LISTED_AS_HOLIDAY_SESSION_UNVERIFIED':
            return {'trading_date':day.isoformat(),'status':'SESSION_NOT_VERIFIED',
                    'market_calendar':calendar,'signal_ready':False}
        async def get_interval(i):
            err = None
            try:
                primary = await fetch_candles(i,day)
            except Exception as exc:
                err = safe_error(exc)
                primary = {'instrument_key':key,'interval':i,'trading_date':day.isoformat(),
                           'candles':[],'source':'upstox_v3_historical'}
            result = await fetch_with_legacy(key,i,day.isoformat(),parse_candles,primary)
            return result,err
        results = await asyncio.gather(*(get_interval(i) for i in (1,5,15)),return_exceptions=True)
        failures = {str(i):type(r).__name__ for i,r in zip((1,5,15),results) if isinstance(r,BaseException)}
        if failures:
            return {'trading_date':day.isoformat(),'status':'UNAVAILABLE',
                    'source_errors':failures,'market_calendar':calendar,'signal_ready':False}
        try:
            evidence = inspect_day(day,*(r[0]['candles'] for r in results))
        except Exception as exc:
            return {'trading_date':day.isoformat(),'status':'VALIDATION_ERROR',
                    'validation_stage':getattr(exc,'stage','inspect_day'), 'validation_error_type':getattr(exc,'cause_type',type(exc).__name__),
                    'validation_error':safe_validation_error(exc),
                    'source_counts':{str(i):len(r[0].get('candles',[])) for i,r in zip((1,5,15),results)},
                    'market_calendar':calendar,'signal_ready':False,'decision':'NO_TRADE'}
        evidence['market_calendar'] = calendar
        evidence['_continuity_input'] = {str(i):r[0]['candles'] for i,r in zip((1,5,15),results)}
        evidence['sources'] = {str(i):{'source':r[0].get('source'),
            'count':len(r[0].get('candles',[])),
            'fallback_status':r[0].get('fallback_status'),
            'primary_error':r[1], 'fallback_error':r[0].get('fallback_error')}
            for i,r in zip((1,5,15),results)}
        try:
            saved = load_day(db_path(),key,day.isoformat())
            evidence['history_persisted'] = bool(saved is not None and saved == results[0][0]['candles'] and evidence['one_minute_complete'])
        except Exception:
            evidence['history_persisted'] = False
        return evidence
    sessions = await asyncio.gather(*(one_day(day) for day in days))
    continuity_inputs = [s.pop('_continuity_input', None) for s in sessions]
    continuity = validate_indicator_continuity(sessions, continuity_inputs)
    complete = all(s.get('one_minute_complete') and s.get('broker_timeframes_reconciled') for s in sessions)
    persisted = all(s.get('history_persisted') for s in sessions)
    return {'version':'0.4.0-dev4','status':'SESSIONS_RECONCILED' if complete else 'ACTION_REQUIRED',
            'session_dates':[d.isoformat() for d in days],'session_count':len(sessions),'complete_and_reconciled_count':sum(bool(s.get('one_minute_complete') and s.get('broker_timeframes_reconciled')) for s in sessions),
            'all_sessions_reconciled':complete,'all_sessions_persisted':persisted,
            'indicator_continuity_verified':continuity['verified'],
            'indicator_continuity':continuity,
            'sessions':sessions,'signal_ready':False,'decision':'NO_TRADE',
            'research_only':True,'automatic_trading':False}


@app.post('/api/history-persistence/sync')
async def history_persistence_sync():
    """Explicit write, validated broker sessions only; no signal/order activation."""
    from history_backfill import db_path, save_day, load_day
    from history_recovery_gate import inspect_day
    from history_sources import fetch_with_legacy
    from nse_calendar_2026 import session_status
    import asyncio
    path = db_path()
    base = {'version':'0.4.0-dev4','research_only':True,'automatic_trading':False,
            'signal_ready':False,'decision':'NO_TRADE','persistence_durable_verified':False}
    if not path:
        return {**base,'status':'NOT_CONFIGURED','reason':'NST_HISTORY_DB_PATH_NOT_SET',
                'note':'Configure persistent disk before using this endpoint'}
    key = os.getenv('NIFTY_INSTRUMENT_KEY',KEY)
    days = recent_completed_sessions()
    entries=[]
    for day in days:
        entry={'trading_date':day.isoformat(),'persisted':False,'readback_verified':False}
        try:
            if session_status(day)['status'] != 'NOT_LISTED_AS_HOLIDAY_SESSION_UNVERIFIED':
                entry['status']='CALENDAR_NOT_ELIGIBLE';entries.append(entry);continue
            async def fetch(i):
                try:
                    primary=await fetch_candles(i,day)
                except Exception:
                    primary={'instrument_key':key,'interval':i,'trading_date':day.isoformat(),
                             'candles':[],'source':'upstox_v3_historical'}
                return await fetch_with_legacy(key,i,day.isoformat(),parse_candles,primary)
            sources=await asyncio.gather(*(fetch(i) for i in (1,5,15)))
            evidence=inspect_day(day,*(r['candles'] for r in sources))
            if not (evidence['one_minute_complete'] and evidence['broker_timeframes_reconciled']):
                entry['status']='VALIDATION_FAILED';entries.append(entry);continue
            candles=sources[0]['candles']
            if not save_day(path,key,day.isoformat(),candles):
                entry['status']='WRITE_FAILED';entries.append(entry);continue
            entry['persisted']=True
            entry['readback_verified']=(load_day(path,key,day.isoformat())==candles)
            entry['status']='READBACK_VERIFIED' if entry['readback_verified'] else 'READBACK_MISMATCH'
        except Exception as exc:
            entry['status']='ERROR';entry['error_type']=type(exc).__name__
        entries.append(entry)
    verified=all(x['readback_verified'] for x in entries)
    return {**base,'status':'READBACK_VERIFIED' if verified else 'ACTION_REQUIRED',
            'all_sessions_persisted':verified,'sessions':entries,
            'note':'Same-process readback does not establish restart or Render disk durability'}


@app.post('/api/supabase-history/sync')
async def supabase_history_sync():
    """Explicit broker-validated history sync; never enables trading."""
    from supabase_history import config, save_and_verify
    from history_recovery_gate import inspect_day
    from history_sources import fetch_with_legacy
    from nse_calendar_2026 import session_status
    import asyncio
    base = {'version':'0.4.0-dev4','research_only':True,'automatic_trading':False,
            'signal_ready':False,'decision':'NO_TRADE','durability_after_restart_verified':False}
    if config() is None:
        return {**base,'status':'NOT_CONFIGURED',
                'reason':'NST_SUPABASE_URL_OR_SERVICE_ROLE_KEY_NOT_SET'}
    key=os.getenv('NIFTY_INSTRUMENT_KEY',KEY)
    entries=[]
    for day in recent_completed_sessions():
        entry={'trading_date':day.isoformat(),'readback_verified':False}
        try:
            if session_status(day)['status'] != 'NOT_LISTED_AS_HOLIDAY_SESSION_UNVERIFIED':
                entry['status']='CALENDAR_NOT_ELIGIBLE'
                entries.append(entry)
                continue
            async def get_interval(i):
                try:
                    primary=await fetch_candles(i,day)
                except Exception:
                    primary={'instrument_key':key,'interval':i,'trading_date':day.isoformat(),
                             'candles':[],'source':'upstox_v3_historical'}
                return await fetch_with_legacy(key,i,day.isoformat(),parse_candles,primary)
            sources=await asyncio.gather(*(get_interval(i) for i in (1,5,15)))
            evidence=inspect_day(day,*(r['candles'] for r in sources))
            if not (evidence['one_minute_complete'] and evidence['broker_timeframes_reconciled']):
                entry['status']='VALIDATION_FAILED'
            else:
                entry.update(await save_and_verify(key,day.isoformat(),sources[0]['candles']))
        except Exception as exc:
            entry['status']='ERROR'
            entry['error_type']=type(exc).__name__
        entries.append(entry)
    verified=all(e['readback_verified'] for e in entries)
    return {**base,'status':'READBACK_VERIFIED' if verified else 'ACTION_REQUIRED',
            'all_sessions_readback_verified':verified,'sessions':entries,
            'note':'Readback is not a restart durability test; signal engine not certified'}

@app.get('/api/option-bbo-evidence-r1')
async def option_bbo_evidence_r1():
    """Read-only REST/WS observations with bounded receipt-time evidence."""
    from datetime import datetime, timezone
    from option_subscription import option_subscription
    from option_bbo_evidence_r1 import compare
    from option_bbo_timing_r1 import timing_evidence
    from bbo_provenance_reconnect_r1 import provenance_and_reconnect
    before = option_subscription.snapshot()
    started = datetime.now(timezone.utc)
    if not before.get('instrument_key'):
        after = option_subscription.snapshot()
        ended = datetime.now(timezone.utc)
        return {**compare(before, after, []),
                'timing_evidence': timing_evidence(before, after, started, ended),
                'provenance_reconnect_evidence': provenance_and_reconnect(before, after, [], timing_evidence(before, after, started, ended))}
    try:
        expiries = await available_expiries()
        expiry = expiries.get('selected_expiry')
        if not expiry:
            after = option_subscription.snapshot()
            ended = datetime.now(timezone.utc)
            return {**compare(before, after, []),
                    'timing_evidence': timing_evidence(before, after, started, ended),
                    'provenance_reconnect_evidence': provenance_and_reconnect(before, after, [], timing_evidence(before, after, started, ended)),
                    'fetch_error_type': 'NO_BROKER_LISTED_EXPIRY'}
        payload = await option_chain(date.fromisoformat(expiry))
        after = option_subscription.snapshot()
        ended = datetime.now(timezone.utc)
        return {**compare(before, after, payload.get('data'), observed_at=ended),
                'timing_evidence': timing_evidence(before, after, started, ended),
                'provenance_reconnect_evidence': provenance_and_reconnect(before, after, payload.get('data'), timing_evidence(before, after, started, ended)),
                'rest_expiry_queried': expiry,
                'warning': 'Observed REST and WS prices are NOT synchronized exchange BBO timestamps; NO_TRADE.'}
    except Exception as exc:
        after = option_subscription.snapshot()
        ended = datetime.now(timezone.utc)
        return {**compare(before, after, [], observed_at=ended),
                'timing_evidence': timing_evidence(before, after, started, ended),
                'provenance_reconnect_evidence': provenance_and_reconnect(before, after, [], timing_evidence(before, after, started, ended)),
                'fetch_error_type': type(exc).__name__}

@app.get('/api/option-depth-correlation-status')
async def option_depth_correlation_status():
    """Read-only report of option-depth integration readiness.

    The current stream subscribes to NIFTY index LTPC, not an option full-depth
    contract. Never infer option-depth readiness from index stream health.
    """
    from option_depth_correlation import correlate
    from upstox_stream import stream
    from option_subscription import option_subscription
    sub = option_subscription.snapshot()
    key = sub.get('instrument_key')
    active = sub.get('connection') == 'connected' and sub.get('feed_seen') is True
    top = sub.get('observed_top_book')
    decoded = bool(active and sub.get('depth_decoded') is True and isinstance(top, dict))
    key_matches = bool(decoded and key and top.get('instrument_key') == key)
    from math import isfinite
    def valid_price(value):
        if isinstance(value, bool):
            return None
        try:
            value = float(value)
            return value if isfinite(value) and value > 0 else None
        except (TypeError, ValueError, OverflowError):
            return None
    bid = valid_price(top.get('bid')) if decoded else None
    ask = valid_price(top.get('ask')) if decoded else None
    book_valid = bid is not None and ask is not None and ask >= bid
    checks_not_yet_observable = []
    blockers = []
    if not key:
        blockers.append('OPTION_CONTRACT_INSTRUMENT_KEY_NOT_SELECTED')
    if not active:
        blockers.append('WEBSOCKET_V3_OPTION_FULL_DEPTH_NOT_SUBSCRIBED')
    if not decoded:
        blockers.append('WEBSOCKET_OPTION_DEPTH_MISSING')
        checks_not_yet_observable.extend(['OPTION_CONTRACT_KEY_MISMATCH', 'WEBSOCKET_BID_ASK_INVALID'])
    else:
        if not key_matches:
            blockers.append('OPTION_CONTRACT_KEY_MISMATCH')
        if not book_valid:
            blockers.append('WEBSOCKET_BID_ASK_INVALID')
    # A broker receipt time is useful for freshness diagnostics, but is NOT
    # the exchange BBO timestamp. REST BBO is not cached with a comparable
    # observation time, so cross-source price equality cannot be certified.
    receipt_at = sub.get('websocket_receipt_at_utc')
    receipt_age = sub.get('websocket_receipt_age_seconds')
    receipt_valid = bool(decoded and isinstance(receipt_at, str) and receipt_at
                         and isinstance(receipt_age, (int, float))
                         and not isinstance(receipt_age, bool)
                         and 0 <= receipt_age <= 10)
    generation_matches = sub.get('depth_current_generation_matches') is True
    if not receipt_valid:
        blockers.append('WEBSOCKET_RECEIPT_TIME_MISSING_OR_STALE')
    if decoded and not generation_matches:
        blockers.append('CONNECTION_GENERATION_UNVERIFIED')
    checks_not_yet_observable.extend(['REST_BID_ASK_INVALID',
                                      'REST_WEBSOCKET_DEPTH_MISMATCH'])
    blockers.extend(['REST_WEBSOCKET_BBO_CORRELATION_PENDING',
                     'EXCHANGE_BID_ASK_TIMESTAMP_PROVENANCE_UNVERIFIED',
                     'LIVE_REPLAY_AND_RECONNECT_TEST_PENDING'])
    if not sub.get('market_session_open_at_snapshot', False):
        blockers.append('MARKET_SESSION_NOT_VERIFIED_OPEN')
    if decoded and not sub.get('depth_safe_to_display', False):
        blockers.append('OPTION_DEPTH_DISPLAY_SAFETY_GATE_BLOCKED')
    return {'version': app.version, 'research_only': True,
            'automatic_trading': False, 'decision': 'NO_TRADE',
            'option_depth_subscription_active': active,
            'option_subscription': sub,
            'index_stream_connection': stream.snapshot()['connection'],
            'quote_verified': False,
            'websocket_receipt_evidence': {'observed_at_utc': receipt_at if receipt_valid else None,
                                           'age_seconds': receipt_age if receipt_valid else None,
                                           'receipt_fresh': receipt_valid,
                                           'exchange_timestamp_verified': False,
                                           'connection_generation_matches': generation_matches},
            'rest_websocket_correlation': {'status': 'PENDING_COMPARABLE_REST_SNAPSHOT',
                                           'observed': False, 'verified': False},
            'reconnect_replay_certification': {'status': 'PENDING_LIVE_TEST', 'certified': False},
            'stage': 'option_depth_decoded_timestamp_unverified' if decoded and key_matches and book_valid else ('option_full_feed_observed_unverified' if active else 'option_depth_subscription_pending'),
            'evidence_status': 'DEPTH_OBSERVED_UNVERIFIED' if decoded else 'DEPTH_NOT_OBSERVED',
            'checks_not_yet_observable': list(dict.fromkeys(checks_not_yet_observable)),
            'blockers': list(dict.fromkeys(blockers)),
            'warning': 'Decoded WebSocket BBO is observational only; REST correlation, exchange BBO timestamp and reconnect certification remain pending.'}
@app.get('/api/reconnect-replay-safety-r1')
async def reconnect_replay_safety_r1():
    """Isolated deterministic simulation; never touches the live Upstox stream."""
    from reconnect_replay_safety_r1 import run_isolated_scenarios
    return run_isolated_scenarios()

@app.get('/api/strategy-research-r1')
async def strategy_research_r1():
    from strategy_research_r1 import compare, BUILD
    try:
        return compare(await _warmup_mtf_diagnostics())
    except Exception as exc:
        return {'strategy_build': BUILD, 'research_only': True, 'automatic_trading': False, 'decision': 'NO_TRADE', 'signal_ready': False, 'strategy_validated': False, 'status': 'EVIDENCE_UNAVAILABLE', 'error_type': type(exc).__name__}

@app.get('/api/strategy-comparison-r1')
async def strategy_comparison_r1():
    from strategy_comparison_r1 import compare, BUILD
    try:
        return compare(await _warmup_mtf_diagnostics())
    except Exception as exc:
        return {'strategy_build':BUILD,'research_only':True,'automatic_trading':False,'decision':'NO_TRADE','signal_ready':False,'strategy_validated':False,'status':'EVIDENCE_UNAVAILABLE','error_type':type(exc).__name__}

@app.get('/api/strategy-history-batch-r1')
async def strategy_history_batch_r1(offset: int = Query(0,ge=0,le=90), count: int = Query(3,ge=1,le=5)):
    """Small bounded diagnostic batches, separate from live warmup."""
    from strategy_history_r1 import collect, BUILD
    days=recent_completed_sessions(count=offset+count)
    selected=days[:count]
    try:
        return await collect(selected,fetch_candles)
    except Exception as exc:
        return {'strategy_build':BUILD,'research_only':True,'automatic_trading':False,'decision':'NO_TRADE','strategy_validated':False,'error_type':type(exc).__name__}

# Opt-in at deployment, no public endpoint can trigger expensive collection.
async def start_strategy_archive_r1():
    from strategy_archive_r1 import archive
    if os.getenv('NST_STRATEGY_ARCHIVE_ENABLED') == '1':
        archive.start(recent_completed_sessions(count=90),fetch_candles,os.getenv('NIFTY_INSTRUMENT_KEY',KEY),os.getenv('NST_STRATEGY_DB_PATH','strategy_history.sqlite3'))

@app.get('/api/strategy-archive-r1')
async def strategy_archive_r1():
    from strategy_archive_r1 import archive
    return archive.snapshot()

@app.get('/api/strategy-risk-r1')
async def strategy_risk_r1():
    from strategy_risk_r1 import status
    return status()

@app.get('/api/strategy-prospective-r1')
async def strategy_prospective_r1():
    from strategy_prospective_r1 import collector
    return collector.report()

@app.get('/api/strategy-expired-probe-r1')
async def strategy_expired_probe_r1():
    from strategy_prospective_r1 import expired_probe
    if os.getenv('NST_EXPIRED_PROBE_ENABLED') != '1':
        return {'status':'DISABLED','research_only':True,'decision':'NO_TRADE'}
    try:
        expiry=date.fromisoformat(os.getenv('NST_EXPIRED_PROBE_DATE',''))
        return await expired_probe(get_json,expiry,expiry)
    except ValueError:
        return {'status':'INVALID_PROBE_DATE','research_only':True,'decision':'NO_TRADE'}

@app.get('/api/strategy-premium-r1')
async def strategy_premium_r1():
    from strategy_premium_r1 import probe
    if os.getenv('NST_EXPIRED_PROBE_ENABLED')!='1':
        return {'status':'DISABLED','decision':'NO_TRADE'}
    try:
        expiry=date.fromisoformat(os.getenv('NST_EXPIRED_PROBE_DATE',''))
        return await probe(get_json,expiry,expiry)
    except ValueError:
        return {'status':'INVALID_DATE','decision':'NO_TRADE'}

@app.get('/api/strategy-dynamic-r1')
async def strategy_dynamic_r1():
    from strategy_dynamic_r1 import status
    return status()

@app.get('/api/strategy-mapping-r1')
async def strategy_mapping_r1():
    from strategy_mapping_r1 import status
    return status()

@app.get('/api/strategy-mapping-batch-r1')
async def strategy_mapping_batch_r1(expiry:date, fees:float=Query(...,ge=0,le=10000), slippage:float=Query(...,ge=0,le=1000), min_premium:float=Query(...,gt=0,le=10000), offset:int=Query(0,ge=0,le=10000), count:int=Query(1,ge=1,le=2), signal_date:date|None=None):
    from strategy_archive_r1 import archive
    from strategy_mapping_batch_r1 import batch
    return await batch(archive.snapshot(),get_json,expiry,offset,count,fees,slippage,min_premium,signal_date)

@app.get("/api/strategy-mapping-inventory-r1")
async def strategy_mapping_inventory_r1():
    from strategy_archive_r1 import archive
    from strategy_mapping_batch_r1 import inventory
    return inventory(archive.snapshot())

@app.get('/api/strategy-bulk-r1')
@app.post('/api/strategy-bulk-r1')
async def strategy_bulk_r1(request: Request, fees:float=Query(...,ge=0,le=10000), slippage:float=Query(...,ge=0,le=1000), min_premium:float=Query(...,gt=0,le=10000), x_nst_bulk_token:str=Header(default=""), x_nst_dataset:str=Header(default="")):
    import hmac
    from strategy_bulk_r1 import run, Store, SAFE
    from supabase_history import config
    from strategy_archive_r1 import archive
    secret=os.getenv('NST_BULK_TOKEN','')
    if not secret or not hmac.compare_digest(x_nst_bulk_token,secret):
        return dict(SAFE,status='AUTH_REQUIRED')
    settings=config()
    if not settings:return dict(SAFE,status='STORAGE_NOT_CONFIGURED')
    try:return await run(archive.snapshot(),get_json,Store(settings),fees,slippage,min_premium,request.method=='POST',x_nst_dataset)
    except Exception as exc:return dict(SAFE,status='RETRY_REQUIRED',error_type=type(exc).__name__)

@app.get('/bulk-backtesting', response_class=HTMLResponse)
async def bulk_backtesting_browser():
    return HTMLResponse(Path(__file__).with_name('bulk_browser_r1.html').read_text(encoding='utf-8'), headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Frame-Options':'DENY','Content-Security-Policy':"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'"})

@app.get('/api/strategy22-r1')
async def strategy22_r1(job_id:str=Query(...,min_length=64,max_length=64),offset:int=Query(0,ge=0,le=10000),x_nst_bulk_token:str=Header(default='')):
    import hmac
    from strategy22_r1 import audit_one, SAFETY
    from strategy_bulk_r1 import Store
    from strategy_premium_archive_r1 import configured_archive
    from supabase_history import config
    secret=os.getenv('NST_BULK_TOKEN','')
    if not secret or not hmac.compare_digest(secret,x_nst_bulk_token):return dict(SAFETY,status='AUTH_REQUIRED')
    settings=config();remote=configured_archive()
    if not settings or not remote:return dict(SAFETY,status='ARCHIVE_NOT_CONFIGURED')
    try:return await audit_one(Store(settings),remote,get_json,job_id,offset)
    except Exception as exc:return dict(SAFETY,status='RETRY_REQUIRED',error_type=type(exc).__name__)

@app.get('/strategy22-backtesting', response_class=HTMLResponse)
async def strategy22_browser():
    return HTMLResponse(Path(__file__).with_name('strategy22_browser.html').read_text(encoding='utf-8'), headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Frame-Options':'DENY','Content-Security-Policy':"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'"})
@app.get('/api/strategy23-r1')
async def strategy23_r1(job_id:str=Query(...,min_length=64,max_length=64),offset:int=Query(0,ge=0,le=10000),x_nst_bulk_token:str=Header(default='')):
    import hmac
    from strategy23_r1 import audit_one, SAFETY
    from strategy_bulk_r1 import Store
    from strategy_premium_archive_r1 import configured_archive
    from supabase_history import config
    secret=os.getenv('NST_BULK_TOKEN','')
    if not secret or not hmac.compare_digest(secret,x_nst_bulk_token):return dict(SAFETY,status='AUTH_REQUIRED')
    settings=config();remote=configured_archive()
    if not settings or not remote:return dict(SAFETY,status='ARCHIVE_NOT_CONFIGURED')
    try:return await audit_one(Store(settings),remote,get_json,job_id,offset)
    except Exception as exc:return dict(SAFETY,status='RETRY_REQUIRED',error_type=type(exc).__name__)

@app.get('/strategy23-backtesting', response_class=HTMLResponse)
async def strategy23_browser():
    return HTMLResponse(Path(__file__).with_name('strategy23_browser.html').read_text(encoding='utf-8'), headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Frame-Options':'DENY','Content-Security-Policy':"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'"})

@app.get('/api/strategy24-r1')
async def strategy24_r1(job_id:str=Query(...,min_length=64,max_length=64),offset:int=Query(0,ge=0,le=10000),x_nst_bulk_token:str=Header(default='')):
    import hmac
    from strategy24_r1 import audit_one, SAFETY
    from strategy_bulk_r1 import Store
    from strategy_premium_archive_r1 import configured_archive
    from supabase_history import config
    secret=os.getenv('NST_BULK_TOKEN','')
    if not secret or not hmac.compare_digest(secret,x_nst_bulk_token):return dict(SAFETY,status='AUTH_REQUIRED')
    settings=config();remote=configured_archive()
    if not settings or not remote:return dict(SAFETY,status='ARCHIVE_NOT_CONFIGURED')
    try:return await audit_one(Store(settings),remote,get_json,job_id,offset)
    except Exception as exc:return dict(SAFETY,status='RETRY_REQUIRED',error_type=type(exc).__name__)

@app.get('/strategy24-backtesting', response_class=HTMLResponse)
async def strategy24_browser():
    return HTMLResponse(Path(__file__).with_name('strategy24_browser.html').read_text(encoding='utf-8'), headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Frame-Options':'DENY','Content-Security-Policy':"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'"})

@app.get('/api/strategy25-r1')
async def strategy25_r1(job_id:str=Query(...,min_length=64,max_length=64),offset:int=Query(0,ge=0,le=10000),x_nst_bulk_token:str=Header(default='')):
    import hmac
    from strategy25_r1 import audit_one, SAFETY
    from strategy_bulk_r1 import Store
    from strategy_durable_r1 import RemoteArchive
    from strategy_premium_archive_r1 import configured_archive
    from supabase_history import config
    secret=os.getenv('NST_BULK_TOKEN','')
    if not secret or not hmac.compare_digest(secret,x_nst_bulk_token):return dict(SAFETY,status='AUTH_REQUIRED')
    settings=config();remote=configured_archive()
    if not settings or not remote:return dict(SAFETY,status='ARCHIVE_NOT_CONFIGURED')
    try:return await audit_one(Store(settings),remote,RemoteArchive(settings),get_json,job_id,offset)
    except Exception as exc:return dict(SAFETY,status='RETRY_REQUIRED',error_type=type(exc).__name__)

@app.get('/strategy25-backtesting', response_class=HTMLResponse)
async def strategy25_browser():
    return HTMLResponse(Path(__file__).with_name('strategy25_browser.html').read_text(encoding='utf-8'), headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Frame-Options':'DENY','Content-Security-Policy':"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'"})

@app.get("/api/strategy25-version")
async def strategy25_version():
    from strategy25_r1 import BUILD
    return {"build": BUILD, "expected_build": "R1-20261128-strategy25-fix5"}


@app.get('/api/strategy26-r1')
async def strategy26_r1(job_id:str=Query(...,min_length=64,max_length=64),offset:int=Query(0,ge=0,le=10000),x_nst_bulk_token:str=Header(default='')):
    import hmac
    from strategy26_r1 import audit_one, SAFETY
    from strategy_bulk_r1 import Store
    from strategy_durable_r1 import RemoteArchive
    from strategy_premium_archive_r1 import configured_archive
    from supabase_history import config
    secret=os.getenv('NST_BULK_TOKEN','')
    if not secret or not hmac.compare_digest(secret,x_nst_bulk_token):return dict(SAFETY,status='AUTH_REQUIRED')
    settings=config();remote=configured_archive()
    if not settings or not remote:return dict(SAFETY,status='ARCHIVE_NOT_CONFIGURED')
    try:return await audit_one(Store(settings),remote,RemoteArchive(settings),get_json,job_id,offset)
    except Exception as exc:return dict(SAFETY,status='RETRY_REQUIRED',error_type=type(exc).__name__)

@app.get('/strategy26-backtesting', response_class=HTMLResponse)
async def strategy26_browser():
    return HTMLResponse(Path(__file__).with_name('strategy26_browser.html').read_text(encoding='utf-8'), headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Frame-Options':'DENY','Content-Security-Policy':"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'"})

@app.get("/api/strategy26-version")
async def strategy26_version():
    from strategy26_r1 import BUILD
    return {"build": BUILD, "expected_build": "R1-20261128-strategy26-warmup1"}

@app.get('/api/strategy27-version')
async def strategy27_version():
    from strategy27_r1 import BUILD
    return {'build':BUILD,'expected_build':'R1-20261128-strategy27-risk1'}

@app.post('/api/strategy27-risk')
async def strategy27_risk(request: Request):
    import hmac, json
    from strategy27_r1 import run, BUILD
    secret=os.getenv('NST_BULK_TOKEN','')
    if not secret or not hmac.compare_digest(secret,request.headers.get('x-nst-bulk-token','')):
        return JSONResponse({'status':'AUTH_REQUIRED'},status_code=403)
    raw=bytearray()
    async for chunk in request.stream():
        if len(raw)+len(chunk)>8_000_000:return JSONResponse({'status':'REPORT_TOO_LARGE'},status_code=413)
        raw.extend(chunk)
    try:return run(json.loads(raw))
    except (ValueError,KeyError,TypeError,IndexError,OverflowError):return JSONResponse({'status':'INVALID_REPORT','build':BUILD},status_code=400)

@app.get('/strategy27-backtesting',response_class=HTMLResponse)
async def strategy27_browser():
    return HTMLResponse(Path(__file__).with_name('strategy27_browser.html').read_text(encoding='utf-8'),headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Frame-Options':'DENY','Content-Security-Policy':"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none"+"'"})

@app.get('/api/strategy28-version')
async def strategy28_version():
    from strategy28_r1 import BUILD
    return {'build':BUILD,'expected_build':'R1-20261128-strategy28-holdout1'}

@app.post('/api/strategy28-risk')
async def strategy28_risk(request: Request):
    import hmac, json
    from strategy28_r1 import run, BUILD
    secret=os.getenv('NST_BULK_TOKEN','')
    if not secret or not hmac.compare_digest(secret,request.headers.get('x-nst-bulk-token','')):
        return JSONResponse({'status':'AUTH_REQUIRED'},status_code=403)
    raw=bytearray()
    async for chunk in request.stream():
        if len(raw)+len(chunk)>8_000_000:return JSONResponse({'status':'REPORT_TOO_LARGE'},status_code=413)
        raw.extend(chunk)
    try:return run(json.loads(raw))
    except ValueError as exc:return JSONResponse({'status':str(exc) if str(exc).isupper() else 'INVALID_REPORT','build':BUILD},status_code=400)
    except (KeyError,TypeError,IndexError,OverflowError,AttributeError):return JSONResponse({'status':'INVALID_REPORT','build':BUILD},status_code=400)

@app.get('/strategy28-backtesting',response_class=HTMLResponse)
async def strategy28_browser():
    return HTMLResponse(Path(__file__).with_name('strategy28_browser.html').read_text(encoding='utf-8'),headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Frame-Options':'DENY','Content-Security-Policy':"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none"+"'"})

@app.get('/api/strategy29-version')
async def strategy29_version():
    from strategy29_r1 import BUILD
    return {'build':BUILD,'expected_build':'R1-20261128-strategy29-collect2'}

@app.get('/api/strategy29-day')
async def strategy29_day(day:date,x_nst_bulk_token:str=Header(default='')):
    import hmac
    from strategy29_r1 import day_run,SAFE
    secret=os.getenv('NST_BULK_TOKEN','')
    if not secret or not hmac.compare_digest(secret,x_nst_bulk_token):return dict(SAFE,status='AUTH_REQUIRED')
    try:return await day_run(day,fetch_candles,get_json)
    except Exception as exc:return dict(SAFE,status='RETRY_REQUIRED',error_type=type(exc).__name__)

@app.get('/strategy29-backtesting',response_class=HTMLResponse)
async def strategy29_browser():
    return HTMLResponse(Path(__file__).with_name('strategy29_browser.html').read_text(encoding='utf-8'),headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer'})

@app.get('/api/strategy30-version')
async def strategy30_version():
    from strategy30_r1 import BUILD
    return {'build':BUILD,'expected_build':'R1-build38-historical-range'}

@app.get('/api/strategy30-day')
async def strategy30_day(day:date,x_nst_bulk_token:str=Header(default='')):
    import hmac
    from strategy30_r1 import day_run,SAFE
    secret=os.getenv('NST_BULK_TOKEN','')
    if not secret or not hmac.compare_digest(secret,x_nst_bulk_token):return dict(SAFE,status='AUTH_REQUIRED')
    try:return await day_run(day,fetch_candles,get_json)
    except Exception as exc:return dict(SAFE,status='RETRY_REQUIRED',error_type=type(exc).__name__)

@app.get('/strategy30-backtesting',response_class=HTMLResponse)
async def strategy30_browser():
    return HTMLResponse(Path(__file__).with_name('strategy30_browser.html').read_text(encoding='utf-8'),headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer'})

@app.get('/api/strategy31-version')
async def strategy31_version():
    return {'build':'R1-build38-bulk5'}

@app.get('/api/strategy31-day')
async def strategy31_day(day:date,x_nst_bulk_token:str=Header(default='')):
    import asyncio
    try:
        result=await asyncio.wait_for(strategy30_day(day,x_nst_bulk_token),timeout=75)
    except asyncio.TimeoutError:
        result={"status":"RETRY_REQUIRED","error_type":"COLLECTION_TIMEOUT","research_only":True,"automatic_trading":False}
    from strategy30_r1 import research_partition
    return dict(result,source_build=result.get('build'),build='R1-build38-bulk5',holdout_eligible=False,research_partition=research_partition(day))

@app.get('/strategy31-backtesting',response_class=HTMLResponse)
async def strategy31_browser():
    return HTMLResponse(Path(__file__).with_name('strategy31_browser.html').read_text(encoding='utf-8'),headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer','Content-Security-Policy':"default-src 'none'; script-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'"})


# Research-only, process-local job registry; restart requires a new job.
import asyncio as _s31_asyncio
import uuid as _s31_uuid
from datetime import timedelta as _s31_delta
_s31_jobs = {}
_s31_tasks = set()
_s31_build = 'R1-build38-bulk5'

def _s31_auth(token):
    import hmac
    secret = os.getenv('NST_BULK_TOKEN','')
    return bool(secret and hmac.compare_digest(secret,token))

async def _s31_worker(job, token):
    try:
        for day in job['requested_days']:
            if any(r['requested_day']==day and r['status'] in ('DAY_COMPLETE','CALENDAR_EXCLUDED') for r in job['days']): continue
            job['current_day']=day
            for attempt in range(1,3):
                job['attempt']=attempt
                try:
                    result=await _s31_asyncio.wait_for(strategy31_day(date.fromisoformat(day),token),timeout=80)
                    if not isinstance(result,dict) or not result.get('status'): raise ValueError('invalid result')
                except Exception as exc:
                    result={'status':'RETRY_REQUIRED','error_type':type(exc).__name__}
                if result['status']!='RETRY_REQUIRED': break
            job['days']=[r for r in job['days'] if r['requested_day']!=day]+[dict(result,requested_day=day,attempts=attempt)]
            job['days'].sort(key=lambda r:r['requested_day'])
        job['complete']=len(job['days'])==len(job['requested_days']) and all(r['status'] in ('DAY_COMPLETE','CALENDAR_EXCLUDED') for r in job['days'])
        job['state']='COMPLETE' if job['complete'] else 'RETRY_REQUIRED'
    finally:
        job['current_day']=None
        if job['state']=='RUNNING': job['state']='RETRY_REQUIRED'

def _s31_launch(job,token):
    job['state']='RUNNING'
    task=_s31_asyncio.create_task(_s31_worker(job,token))
    _s31_tasks.add(task);task.add_done_callback(_s31_tasks.discard)

@app.post('/api/strategy31-job')
async def strategy31_job(start:date,end:date,x_nst_bulk_token:str=Header(default='')):
    if not _s31_auth(x_nst_bulk_token): return JSONResponse({'status':'AUTH_REQUIRED'},status_code=403)
    from strategy30_r1 import date_allowed, MIN_RESEARCH_DATE, IST
    now=datetime.now(IST)
    if not (date_allowed(start,now) and date_allowed(end,now) and 0<=(end-start).days<=13): return JSONResponse({'status':'INVALID_RANGE','earliest':str(MIN_RESEARCH_DATE),'max_calendar_days':14,'latest_closed_date':str(now.date() if date_allowed(now.date(),now) else now.date()-_s31_delta(days=1))},status_code=400)
    for existing in _s31_jobs.values():
        if existing['state']=='RUNNING':
            return {'status':'JOB_ALREADY_RUNNING','job_id':existing['job_id'],'build':_s31_build}
    while len(_s31_jobs)>=20: _s31_jobs.pop(next(iter(_s31_jobs)))
    key=_s31_uuid.uuid4().hex
    job=dict(job_id=key,build=_s31_build,state='RUNNING',complete=False,research_only=True,automatic_trading=False,decision='NO_TRADE',holdout_eligible=False,current_day=None,days=[],requested_days=[(start+_s31_delta(days=i)).isoformat() for i in range((end-start).days+1)])
    _s31_jobs[key]=job;_s31_launch(job,x_nst_bulk_token)
    return {'job_id':key,'build':_s31_build}

@app.get('/api/strategy31-job/{key}')
async def strategy31_job_status(key:str,x_nst_bulk_token:str=Header(default='')):
    if not _s31_auth(x_nst_bulk_token): return JSONResponse({'status':'AUTH_REQUIRED'},status_code=403)
    if key not in _s31_jobs: return JSONResponse({'status':'JOB_NOT_FOUND_RESTART_REQUIRED'},status_code=404)
    return JSONResponse(_s31_jobs[key],headers={'Cache-Control':'no-store'})

@app.post('/api/strategy31-job/{key}/resume')
async def strategy31_job_resume(key:str,x_nst_bulk_token:str=Header(default='')):
    if not _s31_auth(x_nst_bulk_token): return JSONResponse({'status':'AUTH_REQUIRED'},status_code=403)
    job=_s31_jobs.get(key)
    if not job: return JSONResponse({'status':'JOB_NOT_FOUND_RESTART_REQUIRED'},status_code=404)
    if job['state']=='RETRY_REQUIRED' and not any(j['state']=='RUNNING' for j in _s31_jobs.values()): _s31_launch(job,x_nst_bulk_token)
    return {'state':job['state'],'job_id':key}

@app.get('/api/strategy32-version')
async def strategy32_version():
    from strategy32_r1 import BUILD
    return {'build':BUILD}

@app.post('/api/strategy32-audit')
async def strategy32_audit(request:Request):
    import json
    from strategy32_r1 import run
    if not _s31_auth(request.headers.get('x-nst-bulk-token','')):return JSONResponse({'status':'AUTH_REQUIRED'},status_code=403)
    raw=bytearray()
    async for chunk in request.stream():
        if len(raw)+len(chunk)>8000000:return JSONResponse({'status':'REPORT_TOO_LARGE'},status_code=413)
        raw.extend(chunk)
    try:return run(json.loads(raw))
    except (ValueError,KeyError,TypeError,IndexError,AttributeError,OverflowError):return JSONResponse({'status':'INVALID_REPORT'},status_code=400)

@app.get('/strategy32-backtesting',response_class=HTMLResponse)
async def strategy32_browser():
    return HTMLResponse(Path(__file__).with_name('strategy32_browser.html').read_text(encoding='utf-8'),headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer','Content-Security-Policy':"default-src 'none'; script-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'"})

@app.get('/api/strategy33-version')
async def strategy33_version():
    from strategy33_r1 import BUILD
    return {'build':BUILD}

@app.post('/api/strategy33-reconcile')
async def strategy33_reconcile(request:Request):
    import json
    from strategy33_r1 import run
    token=request.headers.get('x-nst-bulk-token','')
    if not _s31_auth(token):return JSONResponse({'status':'AUTH_REQUIRED'},status_code=403)
    raw=bytearray()
    async for chunk in request.stream():
        if len(raw)+len(chunk)>8000000:return JSONResponse({'status':'REPORT_TOO_LARGE'},status_code=413)
        raw.extend(chunk)
    try:
        data=json.loads(raw)
        if len(data['days'])!=1:return JSONResponse({'status':'ONE_DAY_REQUIRED'},status_code=400)
        return await run(data,lambda d:strategy30_day(d,token))
    except (ValueError,KeyError,TypeError,IndexError,AttributeError,OverflowError):return JSONResponse({'status':'INVALID_REPORT'},status_code=400)

@app.get('/strategy33-backtesting',response_class=HTMLResponse)
async def strategy33_browser():
    return HTMLResponse(Path(__file__).with_name('strategy33_browser.html').read_text(encoding='utf-8'),headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer','Content-Security-Policy':"default-src 'none'; script-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'"})

@app.get('/api/strategy34-version')
async def strategy34_version():
    from strategy34_r1 import BUILD
    return {'build':BUILD}

@app.post('/api/strategy34-retry')
async def strategy34_retry(request:Request):
    from strategy34_r1 import run,digest
    from strategy30_r1 import day_run
    import json
    if not _s31_auth(request.headers.get('x-nst-bulk-token','')):return JSONResponse({'status':'AUTH_REQUIRED'},status_code=403)
    raw=bytearray()
    async for chunk in request.stream():
        if len(raw)+len(chunk)>8000000:return JSONResponse({'status':'REPORT_TOO_LARGE'},status_code=413)
        raw.extend(chunk)
    async def collect(d):
        captures=[]
        async def index(n,day):
            p=await fetch_candles(n,day)
            captures.append(dict(source='Upstox normalized index',day=str(day),interval=n,instrument=p.get('instrument_key'),candles=p['candles'],sha256=digest(p['candles'])))
            return p
        async def broker(path,params=None):
            p=await get_json(path,params) if params is not None else await get_json(path)
            if 'historical-candle' in path:
                rows=(p.get('data') or {}).get('candles',[])
                captures.append(dict(source='Upstox premium',path=path,candles=rows,sha256=digest(rows)))
            return p
        result=await day_run(d,index,broker)
        return result,captures
    try:
        data=json.loads(raw);return await run(data['day'],data['original'],collect)
    except (ValueError,KeyError,TypeError,AttributeError):return JSONResponse({'status':'INVALID_REPORT'},status_code=400)

@app.get('/strategy34-backtesting',response_class=HTMLResponse)
async def strategy34_browser():
    return HTMLResponse(Path(__file__).with_name('strategy34_browser.html').read_text(encoding='utf-8'),headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer','Content-Security-Policy':"default-src 'none'; script-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'"})

@app.get('/api/strategy35-version')
async def strategy35_version():
    from strategy35_r1 import BUILD
    return {'build':BUILD}

@app.post('/api/strategy35-audit')
async def strategy35_audit(request:Request):
    import json
    from strategy35_r1 import run
    if not _s31_auth(request.headers.get('x-nst-bulk-token','')):return JSONResponse({'status':'AUTH_REQUIRED'},status_code=403)
    raw=bytearray()
    async for chunk in request.stream():
        if len(raw)+len(chunk)>8000000:return JSONResponse({'status':'REPORT_TOO_LARGE'},status_code=413)
        raw.extend(chunk)
    try:return run(json.loads(raw))
    except (ValueError,KeyError,TypeError,AttributeError,OverflowError):return JSONResponse({'status':'INVALID_REPORT'},status_code=400)

@app.get('/strategy35-backtesting',response_class=HTMLResponse)
async def strategy35_browser():
    return HTMLResponse(Path(__file__).with_name('strategy35_browser.html').read_text(encoding='utf-8'),headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer','Content-Security-Policy':"default-src 'none'; script-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'"})

@app.get('/api/r1-consolidated-version')
def r1_consolidated_version():
    from r1_consolidated import BUILD
    return {'build':BUILD,'research_only':True,'automatic_trading':False}

@app.post('/api/r1-consolidated-audit')
async def r1_consolidated_audit(request:Request):
    import json
    from r1_consolidated import run
    if not _s31_auth(request.headers.get('x-nst-bulk-token','')):return JSONResponse({'status':'AUTH_REQUIRED'},status_code=403)
    raw=bytearray()
    async for chunk in request.stream():
        if len(raw)+len(chunk)>8000000:return JSONResponse({'status':'REPORT_TOO_LARGE'},status_code=413)
        raw.extend(chunk)
    try:
        data=json.loads(raw);return run(data['coverage'],data['bulk'])
    except (ValueError,KeyError,TypeError,AttributeError,OverflowError):return JSONResponse({'status':'INVALID_OR_UNMATCHED_REPORT'},status_code=400)

@app.get('/r1-consolidated',response_class=HTMLResponse)
def r1_consolidated_browser():
    return HTMLResponse(Path(__file__).with_name('r1_consolidated.html').read_text(encoding='utf-8'),headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer','Content-Security-Policy':"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'"})

@app.get('/api/r1-acceptance')
async def r1_acceptance(observation_id: str | None = None):
    from r1_acceptance import summarize
    from paper_tracker import paper_status
    async def live():
        from upstox import cache_diagnostics
        import time
        budget = cache_diagnostics()
        remaining = budget['cooldown_remaining_seconds']
        if remaining:
            return {'blockers':['LIVE_DIAGNOSTICS_UNAVAILABLE'], 'failure_category':'UPSTREAM_COOLDOWN', 'http_status':503, 'retry_after_seconds':remaining}
        if not candidate_refresh.is_open():
            return {'blockers':['LIVE_DIAGNOSTICS_UNAVAILABLE'], 'failure_category':'MARKET_CLOSED'}
        snapshot = _worker_snapshot()
        if snapshot is None:
            worker = candidate_refresh.snapshot()
            evidence = worker.get('last_error_evidence') if worker.get('status') == 'refresh_failed' else None
            return {'blockers':['LIVE_DIAGNOSTICS_UNAVAILABLE'], 'failure_category':'WORKER_EVIDENCE_PENDING', **(evidence or {})}
        if observation_id is not None and snapshot.get('observation_id') != observation_id:
            return {'blockers':['LIVE_DIAGNOSTICS_UNAVAILABLE'], 'failure_category':'OBSERVATION_CHANGED'}
        return apply_freshness_gate(snapshot, candidate_refresh)
    async def storage():
        try:
            # Same AnyIO worker path as the synchronous paper/status endpoint.
            from starlette.concurrency import run_in_threadpool
            return await asyncio.wait_for(run_in_threadpool(paper_status), timeout=30)
        except TimeoutError:
            return {'failure_category':'STORAGE_CHECK_TIMEOUT'}
        except Exception as exc:
            import logging
            logging.getLogger(__name__).warning('R1 storage check failed: %s', type(exc).__name__)
            return {'failure_category':'STORAGE_CHECK_FAILED', 'storage_error_type':type(exc).__name__}
    diagnostic, journal = await asyncio.gather(live(), storage())
    return summarize(diagnostic,journal)

@app.get('/api/strategy39-version')
async def strategy39_version():
    from strategy39_r1 import BUILD
    return {'build':BUILD,'research_only':True,'automatic_trading':False,'decision':'NO_TRADE'}

@app.get('/api/strategy39-report')
async def strategy39_report():
    from strategy39_r1 import stored_report
    return stored_report()

@app.get('/api/strategy40-version')
async def strategy40_version():
    from strategy40_r1 import BUILD
    return dict(build=BUILD,research_only=True,automatic_trading=False,decision='NO_TRADE')

@app.get('/api/strategy40-report')
async def strategy40_report():
    from strategy40_r1 import BUILD, observe
    snapshot = _worker_snapshot()
    if snapshot is None:
        return dict(build=BUILD,research_only=True,automatic_trading=False,decision='NO_TRADE',signal_ready=False,shadow_candidate=None,status='WORKER_EVIDENCE_PENDING' if candidate_refresh.is_open() else 'MARKET_CLOSED')
    gated = apply_freshness_gate(snapshot, candidate_refresh)
    result = observe(gated)
    result['observation_id'] = gated.get('observation_id')
    result['candidate_freshness'] = gated.get('candidate_freshness')
    if not (gated.get('candidate_freshness') or {}).get('gate_passed'):
        result['shadow_candidate'] = None
        result['blockers'].append('LIVE_QUOTE_GATE_BLOCKED')
    return result

@app.get('/api/strategy41-version')
async def strategy41_version():
    from strategy41_r1 import BUILD
    return dict(build=BUILD,research_only=True,automatic_trading=False,decision='NO_TRADE')

@app.get('/api/strategy41-report')
async def strategy41_report():
    from strategy41_r1 import BUILD, observe
    snapshot = _worker_snapshot()
    if not candidate_refresh.is_open():
        return dict(build=BUILD,research_only=True,automatic_trading=False,decision='NO_TRADE',signal_ready=False,shadow_candidate=None,status='MARKET_CLOSED')
    if snapshot is None:
        return dict(build=BUILD,research_only=True,automatic_trading=False,decision='NO_TRADE',signal_ready=False,shadow_candidate=None,status='WORKER_EVIDENCE_PENDING')
    gated = apply_freshness_gate(snapshot, candidate_refresh)
    return observe(gated)

@app.get('/api/strategy45-version')
async def strategy45_version():
    from strategy45_r1 import BUILD
    return dict(build=BUILD,research_only=True,automatic_trading=False,decision='NO_TRADE')

@app.get('/api/strategy45-report')
async def strategy45_report():
    from strategy45_r1 import report
    opened = candidate_refresh.is_open()
    snapshot = _worker_snapshot() if opened else None
    return report(apply_freshness_gate(snapshot, candidate_refresh) if snapshot is not None else None, opened)

@app.get('/api/strategy46-version')
async def strategy46_version():
    return dict(build='R1-build46-unified-dashboard',research_only=True,automatic_trading=False,decision='NO_TRADE')

@app.get('/api/strategy46-report')
async def strategy46_report():
    result = await strategy45_report()
    return dict(result, build='R1-build46-unified-dashboard', execution_limit_verified=False)

@app.get('/api/strategy48-version')
async def strategy48_version():
    from strategy48_r1 import BUILD
    return dict(build=BUILD,research_only=True,automatic_trading=False,decision='NO_TRADE')

@app.get('/api/strategy48-report')
async def strategy48_report():
    from strategy48_r1 import report
    from strategy45_r1 import report as prior
    opened = candidate_refresh.is_open()
    snapshot = _worker_snapshot() if opened else None
    gated = apply_freshness_gate(snapshot, candidate_refresh) if snapshot is not None else None
    return report(prior(gated, opened), gated)

@app.get('/api/strategy49-version')
async def strategy49_version():
    from strategy49_r1 import BUILD
    return dict(build=BUILD,research_only=True,automatic_trading=False,decision='NO_TRADE')

@app.get('/api/strategy49-report')
async def strategy49_report():
    from strategy49_r1 import acceptance
    return acceptance(await strategy48_report(), datetime.now(timezone.utc))

@app.get('/api/strategy50-version')
async def strategy50_version():
    from strategy50_r1 import BUILD
    return dict(build=BUILD,research_only=True,automatic_trading=False,decision='NO_TRADE')

@app.get('/api/strategy50-report')
async def strategy50_report():
    from strategy50_r1 import report
    opened = candidate_refresh.is_open()
    snapshot = _worker_snapshot() if opened else None
    gated = apply_freshness_gate(snapshot, candidate_refresh) if snapshot is not None else None
    return report(gated, opened, datetime.now(timezone.utc))

@app.get('/api/strategy53-version')
@app.get('/api/strategy52-version')
async def strategy52_version():
    from strategy52_r1 import BUILD
    return dict(build=BUILD,research_only=True,automatic_trading=False,decision='NO_TRADE')

@app.get('/api/strategy53-report')
@app.get('/api/strategy52-report')
async def strategy52_report():
    from strategy52_r1 import report
    opened=candidate_refresh.is_open()
    snapshot=_worker_snapshot() if opened else None
    gated=apply_freshness_gate(snapshot,candidate_refresh) if snapshot is not None else None
    return report(gated,opened,datetime.now(timezone.utc))

@app.post('/api/strategy52-broker-audit')
async def strategy52_broker_audit(request: Request):
    from strategy52_r1 import broker_audit, BUILD
    if not _s31_auth(request.headers.get('x-nst-bulk-token','')):
        return JSONResponse({'status':'AUTH_REQUIRED'},status_code=403)
    try:
        payload=await asyncio.wait_for(get_json('/v2/order/trades/get-trades-for-day'),timeout=25)
        result=broker_audit(payload,datetime.now(timezone.utc))
    except Exception as exc:
        result=dict(status='TRADE_BOOK_UNAVAILABLE',execution_limit_verified=False,**_safe_broker_error(exc))
    return dict(result,build=BUILD,research_only=True,automatic_trading=False,decision='NO_TRADE')
