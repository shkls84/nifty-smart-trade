"""New-date collection using frozen signal rules; OHLC scenarios only."""
from datetime import datetime,date,timedelta
from urllib.parse import quote
from strategy_history_r1 import collect, IST
from strategy_bulk_r1 import opportunities
from strategy_mapping_r1 import select_contracts
from strategy26_r1 import experiment, BUILD as SOURCE_BUILD, KEY
from strategy_premium_r1 import quality
from strategy_risk_r1 import stamp
from nse_calendar_2026 import session_status
from supabase_history import digest
BUILD='R1-20261128-strategy29-collect2'
SAFE=dict(build=BUILD,research_only=True,automatic_trading=False,decision='NO_TRADE')
async def day_run(day,fetch_candles,fetch):
    if day<=date(2026,11,23) or day>=datetime.now(IST).date(): return dict(SAFE,status='DATE_BLOCKED')
    if session_status(day)['status']!='NOT_LISTED_AS_HOLIDAY_SESSION_UNVERIFIED':return dict(SAFE,status='CALENDAR_EXCLUDED',day=str(day))
    days=[]; d=day
    while len(days)<11:
        if session_status(d)['status']=='NOT_LISTED_AS_HOLIDAY_SESSION_UNVERIFIED':days.append(d)
        d-=timedelta(days=1)
    captured={}
    async def read(n,d):
        p=await fetch_candles(n,d)
        if p.get('instrument_key')!=KEY:raise ValueError('INDEX_KEY_MISMATCH')
        captured[d,n]=p['candles'];return p
    result=await collect(days,read)
    if result['fetch_failures'] or not result['historical_source_reconciled']:return dict(SAFE,status='INDEX_HISTORY_BLOCKED',failures=result['fetch_failures'])
    events=opportunities([e for e in result['historical_signal_events'] if stamp(e['timestamp']).astimezone(IST).date()==day])
    if not events:return dict(SAFE,status='DAY_COMPLETE',day=str(day),records=[])
    expiries=await fetch('/v2/expired-instruments/expiries',{'instrument_key':KEY})
    choices=sorted(date.fromisoformat(x) for x in expiries.get('data',[]) if date.fromisoformat(x)>=day and date.fromisoformat(x)<datetime.now(IST).date())
    if not choices:
        active=await fetch('/v2/option/contract',{'instrument_key':KEY})
        upcoming=sorted({str(r.get('expiry')) for r in (active.get('data') or []) if isinstance(r,dict) and isinstance(r.get('expiry'),str) and r['expiry']>=str(day)})
        return dict(SAFE,status='WAIT_FOR_CONTRACT_EXPIRY' if upcoming else 'EXPIRY_DISCOVERY_BLOCKED',day=str(day),active_expiries=upcoming,expired_expiry_count=len(expiries.get('data') or []),historical_listing_verified=False)

    expiry=choices[0]; contracts=(await fetch('/v2/expired-instruments/option/contract',{'instrument_key':KEY,'expiry_date':str(expiry)})).get('data',[])
    bars,q=quality([[r[k] for k in ('timestamp','open','high','low','close')] for r in captured[day,1]],day)
    if not q['full_session']:return dict(SAFE,status='INDEX_QUALITY_BLOCKED')
    cache={}; records=[]
    for event in events:
        c=select_contracts(contracts,event['spot'],event['side'],expiry).get('ITM')
        if not c:return dict(SAFE,status='ITM_CONTRACT_MISSING')
        key=c['instrument_key']
        if key not in cache:
            p=await fetch(f'/v2/expired-instruments/historical-candle/{quote(key,safe="")}/1minute/{day}/{day}')
            cache[key]=(p.get('data') or {}).get('candles',[])
        if not quality(cache[key],day)[1]['full_session']:return dict(SAFE,status='PREMIUM_QUALITY_BLOCKED')
        variants,_=experiment(dict(event,expiry=str(expiry)),c,cache[key],bars,dict(fees=50,slippage=1,min_premium=20),[],{'status':'PRIOR_NOT_USED'})
        records.append(dict(event=event,results=[dict(moneyness='ITM',contract=key,variants=variants)],status='RESEARCH_BATCH',build=SOURCE_BUILD))
    return dict(SAFE,status='DAY_COMPLETE',day=str(day),records=records)
