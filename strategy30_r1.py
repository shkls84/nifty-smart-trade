"""New-date collection using frozen signal rules; OHLC scenarios only."""
from datetime import datetime,date,timedelta,time
from urllib.parse import quote
from strategy_history_r1 import collect, IST
from strategy_bulk_r1 import opportunities
from strategy_mapping_r1 import select_contracts
from strategy26_r1 import experiment, BUILD as SOURCE_BUILD, KEY
from strategy_premium_r1 import quality
from strategy_risk_r1 import stamp
from nse_calendar_2026 import session_status
from supabase_history import digest
from strategy37_r1 import signals
from strategy_mapping_r1 import evaluate
BUILD='R1-build38-historical-range'
SAFE=dict(build=BUILD,research_only=True,automatic_trading=False,decision='NO_TRADE')
MIN_RESEARCH_DATE=date(2026,7,21)
TRAINING_END=date(2026,11,23)
def research_partition(day):
    return "DEVELOPMENT_REUSED" if day<=TRAINING_END else "POST_TRAINING_RESEARCH"
def date_allowed(day,now):
    now=now.astimezone(IST)
    return MIN_RESEARCH_DATE<=day<=now.date() and (day!=now.date() or now.time()>=time(15,45))
async def day_run(day,fetch_candles,fetch,now=None):
    now=(now or datetime.now(IST)).astimezone(IST)
    if not date_allowed(day,now): return dict(SAFE,status='DATE_BLOCKED')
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
    result=await collect(days,read,now=now,allow_closed_today=True)
    if result['fetch_failures'] or not result['historical_source_reconciled']:return dict(SAFE,status='INDEX_HISTORY_BLOCKED',failures=result['fetch_failures'])
    events=opportunities([e for e in result['historical_signal_events'] if stamp(e['timestamp']).astimezone(IST).date()==day])
    index_rows, iq=quality([[r[k] for k in ('timestamp','open','high','low','close')] for r in captured[day,1]],day)
    if not iq['full_session']:return dict(SAFE,status='INDEX_QUALITY_BLOCKED')
    events=events+signals(index_rows)
    if not events:return dict(SAFE,status='DAY_COMPLETE',day=str(day),records=[])
    expiries=await fetch('/v2/expired-instruments/expiries',{'instrument_key':KEY})
    expired=sorted(date.fromisoformat(x) for x in expiries.get('data',[]) if date.fromisoformat(x)>=day)
    active=(await fetch('/v2/option/contract',{'instrument_key':KEY})).get('data') or []
    upcoming=sorted({date.fromisoformat(r['expiry']) for r in active if isinstance(r,dict) and isinstance(r.get('expiry'),str) and r['expiry']>=str(day)})
    choices=sorted(set(expired+upcoming))
    if not choices:return dict(SAFE,status='EXPIRY_DISCOVERY_BLOCKED',day=str(day))
    expiry=choices[0]
    mode='ACTIVE' if expiry in upcoming else 'EXPIRED'
    contracts=active if mode=='ACTIVE' else (await fetch('/v2/expired-instruments/option/contract',{'instrument_key':KEY,'expiry_date':str(expiry)})).get('data',[])
    meta=dict(day=str(day),expiry=str(expiry),contract_source=mode,historical_listing_verified=False,holdout_eligible=False)
    bars,q=quality([[r[k] for k in ('timestamp','open','high','low','close')] for r in captured[day,1]],day)
    if not q['full_session']:return dict(SAFE,status='INDEX_QUALITY_BLOCKED')
    previous=days[1]
    prior,pq=quality([[r[k] for k in ('timestamp','open','high','low','close')] for r in captured[previous,1]],previous)
    prior_info={'status':'OK' if pq['full_session'] else 'PRIOR_QUALITY_BLOCKED','day':str(previous),'minutes':len(prior)}
    if not pq['full_session']: prior=[]
    cache={}; records=[]
    for event in events:
        c=select_contracts(contracts,event['spot'],event['side'],expiry).get('ITM')
        if not c:return dict(SAFE,**meta,status='ITM_CONTRACT_MISSING')
        key=c['instrument_key']
        if key not in cache:
            path=(f'/v3/historical-candle/{quote(key,safe="")}/minutes/1/{day}/{day}' if mode=='ACTIVE' else f'/v2/expired-instruments/historical-candle/{quote(key,safe="")}/1minute/{day}/{day}')
            try:p=await fetch(path)
            except Exception as exc:return dict(SAFE,**meta,status='PREMIUM_FETCH_BLOCKED',contract=key,error_type=type(exc).__name__)
            cache[key]=(p.get('data') or {}).get('candles',[])
        if not quality(cache[key],day)[1]['full_session']:return dict(SAFE,**meta,status='PREMIUM_QUALITY_BLOCKED',contract=key,quality=quality(cache[key],day)[1])
        if event.get('research_candidate'):
            stop=7 if event['side']=='CE' else 8
            variants={'alternative_fixed':evaluate(dict(event,expiry=str(expiry)),c,cache[key],fees=50,slippage=1,min_premium=20,minimum=stop,maximum=stop)}
        else:
            variants,_=experiment(dict(event,expiry=str(expiry)),c,cache[key],bars,dict(fees=50,slippage=1,min_premium=20),prior,prior_info)
        records.append(dict(event=event,results=[dict(moneyness='ITM',contract=key,variants=variants)],status='RESEARCH_BATCH',build=SOURCE_BUILD))
    return dict(SAFE,**meta,status='DAY_COMPLETE',records=records,prior_session=prior_info)
