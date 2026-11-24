"""Opt-in receipt-time research collection; never exchange-certified or executable."""
import asyncio
from contextlib import suppress
from datetime import datetime, timezone, date
from urllib.parse import quote
import httpx
from supabase_history import config, digest
from strategy_risk_r1 import number, stamp
BUILD='R1-20261124-strategy13'
TABLE='nst_prospective_quotes'

def observation(sub, candidate, now=None):
    now=now or datetime.now(timezone.utc)
    top=sub.get('observed_top_book') or {}
    key=sub.get('instrument_key')
    if not (candidate.candidate_valid() and key==candidate.candidate_key and isinstance(key,str) and key.startswith('NSE_FO|') and sub.get('depth_safe_to_display') is True and sub.get('depth_current_generation_matches') is True and top.get('instrument_key')==key): return None
    bid,ask=top.get('bid'),top.get('ask')
    if not (number(bid) and number(ask) and 0<bid<=ask): return None
    try: t=stamp(sub['websocket_receipt_at_utc'])
    except (KeyError,ValueError,TypeError,AttributeError): return None
    if not 0<=(now-t).total_seconds()<=10: return None
    return dict(instrument_key=key,timestamp=t.isoformat(),bid=bid,ask=ask,expiry=candidate.candidate_expiry.isoformat(),side=(candidate.last_observation or {}).get('candidate_side'),generation=sub.get('connection_generation'),timestamp_basis='LOCAL_WEBSOCKET_RECEIPT',exchange_timestamp_verified=False,build=BUILD)

async def persist(payload):
    settings=config()
    if not settings: return 'NOT_CONFIGURED'
    url,key=settings; checksum=digest(payload)
    headers={'apikey':key,'Authorization':f'Bearer {key}','Prefer':'resolution=ignore-duplicates,return=minimal'}
    endpoint=f'{url}/rest/v1/{TABLE}'
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r=await client.post(endpoint,headers=headers,json={'id':checksum,'payload':payload})
            if r.status_code not in (200,201,204): return 'WRITE_REJECTED'
            r=await client.get(endpoint,headers=headers,params={'id':f'eq.{checksum}','select':'payload','limit':1})
            if r.status_code!=200: return 'READ_REJECTED'
            return 'READBACK_VERIFIED' if r.json()==[{'payload':payload}] else 'READBACK_MISMATCH'
    except (httpx.HTTPError,ValueError,TypeError): return 'STORAGE_ERROR'

class Collector:
    def __init__(self):
        self.task=None; self.last_id=None; self.saved=0; self.status='NOT_STARTED'
    async def step(self, sub, candidate):
        p=observation(sub,candidate)
        if p is None: self.status='NO_ELIGIBLE_QUOTE'; return
        identity=digest(p)
        if identity==self.last_id: return
        self.status=await persist(p)
        if self.status=='READBACK_VERIFIED': self.last_id=identity; self.saved+=1
    async def run(self, snapshot,candidate):
        while True:
            try: await self.step(snapshot(),candidate)
            except Exception: self.status='COLLECTION_ERROR'
            await asyncio.sleep(5)
    def start(self,snapshot,candidate):
        if self.task is None or self.task.done(): self.task=asyncio.create_task(self.run(snapshot,candidate))
    async def stop(self):
        if self.task:
            self.task.cancel()
            with suppress(asyncio.CancelledError): await self.task
            self.task=None
    def report(self):
        return dict(build=BUILD,research_only=True,automatic_trading=False,decision='NO_TRADE',signal_ready=False,strategy_validated=False,collection_status=self.status,worker_running=self.task is not None and not self.task.done(),process_verified_observations=self.saved,exchange_timestamp_verified=False,historical_bid_ask_availability='UNVERIFIED',confidence_calibrated=False,major_move_alert_enabled=False)
collector=Collector()

async def expired_probe(fetch,expiry,day):
    if day>expiry or expiry>=date.today(): raise ValueError('completed expired contract required')
    result={'build':BUILD,'historical_bid_ask_availability':'UNVERIFIED','research_only':True,'decision':'NO_TRADE','expiry':expiry.isoformat(),'day':day.isoformat()}
    try:
        data=await fetch('/v2/expired-instruments/option/contract',{'instrument_key':'NSE_INDEX|Nifty 50','expiry_date':expiry.isoformat()})
        rows=data.get('data') or []
        keys=[r.get('instrument_key') for r in rows if isinstance(r,dict) and isinstance(r.get('instrument_key'),str)]
        result['contract_count']=len(keys)
        if not keys: result['status']='NO_CONTRACTS'; return result
        path=f'/v2/expired-instruments/historical-candle/{quote(keys[0],safe="")}/1minute/{day.isoformat()}/{day.isoformat()}'
        response=await fetch(path)
        candles=(response.get('data') or {}).get('candles') or []
        result.update(status='CANDLES_RETURNED' if candles else 'NO_CANDLES',contract_key=keys[0],candle_count=len(candles),quote_replay_eligible=False)
    except Exception as exc: result.update(status='PROBE_FAILED',error_type=type(exc).__name__,http_status=getattr(exc,'status_code',None))
    return result
