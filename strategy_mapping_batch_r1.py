"""Bounded historical OHLC research; no trading or public write operations."""
from datetime import date
from urllib.parse import quote
from strategy_mapping_r1 import select_contracts, evaluate
from strategy_risk_r1 import stamp
from strategy_premium_r1 import IST
BUILD='R1-20261125-strategy19'

def inventory(archive):
    from collections import Counter
    events=archive.get('comparison_result',{}).get('historical_signal_events')
    out=dict(build=BUILD,research_only=True,decision='NO_TRADE',archive_status=archive.get('status'),accepted_sessions=archive.get('accepted_sessions'),automatic_trading=False,strategy_validated=False)
    if archive.get('status')!='COMPLETE': return dict(out,status='ARCHIVE_NOT_READY')
    if events is None: return dict(out,status='SIGNAL_EVENTS_MISSING')
    days=Counter(); rules=Counter()
    for e in events:
        days[str(stamp(e['timestamp']).astimezone(IST).date())]+=1
        rules[e['rule']]+=1
    return dict(out,status='READY' if events else 'NO_ARCHIVED_SIGNALS',total_signals=len(events),signal_dates=dict(sorted(days.items())),rules=dict(rules))

async def batch(archive, fetch, expiry, offset, count, fees, slippage, min_premium, signal_date=None):
    out=dict(build=BUILD,research_only=True,automatic_trading=False,decision='NO_TRADE',signal_ready=False,strategy_validated=False,scenario_only=True,quote_replay_eligible=False,results=[])
    if archive.get('status')!='COMPLETE': return dict(out,status='ARCHIVE_NOT_READY')
    if expiry>=date.today(): return dict(out,status='EXPIRY_NOT_COMPLETED')
    events=archive.get('comparison_result',{}).get('historical_signal_events')
    if events is None: return dict(out,status='SIGNAL_EVENTS_MISSING')
    day=signal_date or expiry
    if day>expiry: return dict(out,status='SIGNAL_AFTER_EXPIRY')
    archive_count=len(events)
    events=[e for e in events if stamp(e['timestamp']).astimezone(IST).date()==day]
    out.update(archive_signal_count=archive_count,signal_date=str(day),empty_reason=('NO_ARCHIVED_SIGNALS' if not archive_count else 'NO_SIGNALS_ON_DATE' if not events else 'OFFSET_EXHAUSTED' if offset>=len(events) else None))
    out.update(total_signals=len(events),offset=offset,next_offset=min(offset+count,len(events)),expiry=str(expiry))
    if not events[offset:offset+count]: return dict(out,status='NO_SIGNALS_IN_BATCH')
    try:
        response=await fetch('/v2/expired-instruments/option/contract',{'instrument_key':'NSE_INDEX|Nifty 50','expiry_date':str(expiry)})
        contracts=response.get('data') or []
    except Exception as exc: return dict(out,status='CONTRACT_FETCH_FAILED',error_type=type(exc).__name__)
    from strategy_premium_archive_r1 import configured_archive
    from strategy_premium_r1 import quality
    remote=configured_archive()
    cache={}; sources={}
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
                    rows=await remote.load(key,day) if remote else None
                    sources[key]='ARCHIVE_READBACK' if rows is not None else 'BROKER_ONLY'
                    if rows is None:
                        r=await fetch(f'/v2/expired-instruments/historical-candle/{quote(key,safe="")}/1minute/{day}/{day}')
                        rows=(r.get('data') or {}).get('candles') or []
                        if remote and quality(rows,day)[1]['full_session']:
                            await remote.save(key,day,rows)
                            sources[key]='BROKER_SAVED_READBACK'
                    cache[key]=rows
                item['premium_source']=sources[key]
                item.update(evaluate(signal,contract,cache[key],fees=fees,slippage=slippage,min_premium=min_premium))
            except Exception as exc: item.update(status='SCENARIO_FAILED',error_type=type(exc).__name__)
            out['results'].append(item)
    return dict(out,status='BATCH_RETURNED',scope='HISTORICAL_SIGNAL_DAY',historical_listing_verified=False,durable_premium_archive=bool(remote) and bool(sources) and all(v in ('ARCHIVE_READBACK','BROKER_SAVED_READBACK') for v in sources.values()),premium_archive_configured=bool(remote),premium_archive_verified_contracts=sum(v in ('ARCHIVE_READBACK','BROKER_SAVED_READBACK') for v in sources.values()))
