"""Bounded, resumable OHLC research. Never authorizes orders."""
import asyncio
from datetime import date
import httpx
from supabase_history import config, digest
from strategy_risk_r1 import stamp
from strategy_premium_r1 import IST
from strategy_mapping_batch_r1 import batch
BUILD='R1-20261125-strategy20'
LOCK=asyncio.Lock()
SAFE=dict(build=BUILD,research_only=True,automatic_trading=False,decision='NO_TRADE',signal_ready=False,strategy_validated=False,scenario_only=True,quote_replay_eligible=False)

class Store:
    def __init__(self,settings):
        url,key=settings; self.url=url+'/rest/v1/nst_bulk_results'; self.headers={'apikey':key,'Authorization':'Bearer '+key}
    async def load(self,key):
        async with httpx.AsyncClient(timeout=15) as c:
            r=await c.get(self.url,headers=self.headers,params={'id':'eq.'+key,'select':'payload,sha256'}); r.raise_for_status(); rows=r.json()
        if not rows:return None
        if len(rows)!=1 or digest(rows[0]['payload'])!=rows[0]['sha256']:raise ValueError('invalid checkpoint')
        return rows[0]['payload']
    async def save(self,key,payload):
        async with httpx.AsyncClient(timeout=15) as c:
            r=await c.post(self.url,headers={**self.headers,'Prefer':'resolution=merge-duplicates,return=minimal'},params={'on_conflict':'id'},json=[dict(id=key,payload=payload,sha256=digest(payload))]);r.raise_for_status()
        if await self.load(key)!=payload:raise ValueError('checkpoint mismatch')

def opportunities(events):
    groups={}
    for e in events:
        key=(stamp(e['timestamp']).isoformat(),e['side'])
        if key not in groups:groups[key]=dict(e,rules=[])
        if groups[key]['spot']!=e['spot']:raise ValueError('conflicting spot')
        groups[key]['rules'].append(e['rule'])
    return sorted(groups.values(),key=lambda e:(stamp(e['timestamp']),e['side']))

def metrics(records):
    out={}
    for label in ('ITM','ATM','OTM'):
        for i in range(3):
            values=[r['results'][i]['net_pnl'] for record in records for r in record['results'] if r.get('moneyness')==label and r.get('status')=='SCENARIO_COMPLETE']
            equity=peak=dd=0
            for v in values:
                equity+=v;peak=max(peak,equity);dd=max(dd,peak-equity)
            wins=sum(v>0 for v in values);losses=sum(v<0 for v in values)
            gain=sum(v for v in values if v>0);loss=-sum(v for v in values if v<0)
            out[f'{label}_T{i+1}']=dict(n=len(values),wins=wins,losses=losses,net_pnl=equity,max_drawdown=dd,win_rate=wins/len(values) if values else None,average_win_loss_ratio=(gain/wins)/(loss/losses) if wins and losses else None)
    return out

async def run(archive,fetch,store,fees,slippage,min_premium,advance=False):
    if archive.get('status')!='COMPLETE':return dict(SAFE,status='ARCHIVE_NOT_READY')
    events=archive.get('comparison_result',{}).get('historical_signal_events')
    if not events:return dict(SAFE,status='NO_SIGNALS')
    groups=opportunities(events)
    key=digest(dict(build=BUILD,events=events,fees=fees,slippage=slippage,min_premium=min_premium))
    if LOCK.locked():return dict(SAFE,status='BUSY')
    async with LOCK:
        state=await store.load(key) or dict(records=[],expiries=None)
        records=state['records']; n=len(records)
        if advance and n<len(groups):
            if state['expiries'] is None:
                response=await fetch('/v2/expired-instruments/expiries',{'instrument_key':'NSE_INDEX|Nifty 50'})
                state['expiries']=sorted({str(date.fromisoformat(x)) for x in response.get('data',[]) if date.fromisoformat(x)<date.today()})
                if not state['expiries']:return dict(SAFE,status='EXPIRY_DISCOVERY_EMPTY')
            event=groups[n]; day=stamp(event['timestamp']).astimezone(IST).date()
            expiry=next((date.fromisoformat(x) for x in state['expiries'] if x>=str(day)),None)
            if expiry is None:return dict(SAFE,status='EXPIRY_UNAVAILABLE',signal_date=str(day),processed=n)
            single=dict(status='COMPLETE',comparison_result=dict(historical_signal_events=[event]))
            result=await batch(single,fetch,expiry,0,1,fees,slippage,min_premium,day)
            if result['status']!='BATCH_RETURNED' or any(r['status'] in ('SCENARIO_FAILED','SELECTION_FAILED') for r in result['results']):return dict(SAFE,status='RETRY_REQUIRED',processed=n,detail=result)
            if not result.get('durable_premium_archive'):return dict(SAFE,status='PREMIUM_READBACK_REQUIRED',processed=n,detail=result)
            records.append(dict(event=event,expiry=str(expiry),results=result['results']))
            await store.save(key,state)
        return dict(SAFE,status='COMPLETE' if len(records)==len(groups) else 'PAUSED',job_id=key,total_events=len(events),total_opportunities=len(groups),processed=len(records),metrics=metrics(records),last_record=records[-1] if records else None,historical_listing_verified=False,expiry_policy='nearest completed broker-listed expiry; historical listing unverified',portfolio_simulation=False)
