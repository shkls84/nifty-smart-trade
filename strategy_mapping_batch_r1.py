"""Bounded historical OHLC research; no trading or public write operations."""
from datetime import date
from urllib.parse import quote
from strategy_mapping_r1 import select_contracts, evaluate
from strategy_risk_r1 import stamp
from strategy_premium_r1 import IST
BUILD='R1-20261125-strategy17'

async def batch(archive, fetch, expiry, offset, count, fees, slippage, min_premium):
    out=dict(build=BUILD,research_only=True,automatic_trading=False,decision='NO_TRADE',signal_ready=False,strategy_validated=False,scenario_only=True,quote_replay_eligible=False,results=[])
    if archive.get('status')!='COMPLETE': return dict(out,status='ARCHIVE_NOT_READY')
    if expiry>=date.today(): return dict(out,status='EXPIRY_NOT_COMPLETED')
    events=archive.get('comparison_result',{}).get('historical_signal_events')
    if events is None: return dict(out,status='SIGNAL_EVENTS_MISSING')
    # Explicit expiry-day pilot: no assumption about historical listing dates.
    events=[e for e in events if stamp(e['timestamp']).astimezone(IST).date()==expiry]
    out.update(total_signals=len(events),offset=offset,next_offset=min(offset+count,len(events)),expiry=str(expiry))
    if not events[offset:offset+count]: return dict(out,status='NO_SIGNALS_IN_BATCH')
    try:
        response=await fetch('/v2/expired-instruments/option/contract',{'instrument_key':'NSE_INDEX|Nifty 50','expiry_date':str(expiry)})
        contracts=response.get('data') or []
    except Exception as exc: return dict(out,status='CONTRACT_FETCH_FAILED',error_type=type(exc).__name__)
    cache={}
    for event in events[offset:offset+count]:
        signal={**event,'expiry':str(expiry)}
        try: selected=select_contracts(contracts,event['spot'],event['side'],expiry)
        except Exception as exc:
            out['results'].append(dict(signal=signal,status='SELECTION_FAILED',error_type=type(exc).__name__)); continue
        if not selected: out['results'].append(dict(signal=signal,status='NO_CONTRACT'))
        for label,contract in selected.items():
            key=contract['instrument_key']; item=dict(signal=signal,moneyness=label,contract=key,strike=contract['strike_price'])
            try:
                if key not in cache:
                    r=await fetch(f'/v2/expired-instruments/historical-candle/{quote(key,safe="")}/1minute/{expiry}/{expiry}')
                    cache[key]=(r.get('data') or {}).get('candles') or []
                item.update(evaluate(signal,contract,cache[key],fees=fees,slippage=slippage,min_premium=min_premium))
            except Exception as exc: item.update(status='SCENARIO_FAILED',error_type=type(exc).__name__)
            out['results'].append(item)
    return dict(out,status='BATCH_RETURNED',scope='EXPIRY_DAY_ONLY',durable_premium_archive=False)
