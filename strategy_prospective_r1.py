"""Opt-in receipt-time research collection; never exchange-certified or executable."""
import asyncio
import logging
import time
from collections import Counter
from contextlib import suppress
from datetime import datetime, timezone, date
from urllib.parse import quote
import httpx
from supabase_history import config, digest
from strategy_risk_r1 import number, stamp
BUILD='R1-20261125-strategy16-reliability'
log=logging.getLogger(__name__)
TABLE='nst_prospective_quotes'

def inspect_observation(sub, candidate, now=None):
    now=now or datetime.now(timezone.utc)
    top=sub.get('observed_top_book') or {}
    key=sub.get('instrument_key')
    if not candidate.candidate_valid():
        if hasattr(candidate,'is_open') and not candidate.is_open(): return None,'MARKET_CLOSED'
        return None,'CANDIDATE_INVALID_OR_STALE'
    if not isinstance(key,str) or not key.startswith('NSE_FO|') or key!=candidate.candidate_key: return None,'CONTRACT_MISMATCH'
    if sub.get('depth_current_generation_matches') is not True: return None,'GENERATION_UNVERIFIED'
    if sub.get('depth_safe_to_display') is not True: return None,'DEPTH_UNSAFE_OR_DISCONNECTED'
    if top.get('instrument_key')!=key: return None,'BOOK_CONTRACT_MISMATCH' 
    bid,ask=top.get('bid'),top.get('ask')
    if not (number(bid) and number(ask) and 0<bid<=ask): return None,'INVALID_BOOK'
    try: t=stamp(sub['websocket_receipt_at_utc'])
    except (KeyError,ValueError,TypeError,AttributeError): return None,'RECEIPT_MISSING_OR_INVALID'
    if not 0<=(now-t).total_seconds()<=10: return None,'RECEIPT_STALE_OR_FUTURE'
    return dict(instrument_key=key,timestamp=t.isoformat(),bid=bid,ask=ask,expiry=candidate.candidate_expiry.isoformat(),side=(candidate.last_observation or {}).get('candidate_side'),generation=sub.get('connection_generation'),strike=(candidate.last_observation or {}).get('strike'),trend_context=(candidate.last_observation or {}).get('trend_context'),timestamp_basis='LOCAL_WEBSOCKET_RECEIPT',exchange_timestamp_verified=False,build=BUILD),'ELIGIBLE'

def observation(sub,candidate,now=None):
    return inspect_observation(sub,candidate,now)[0]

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
        self.task=None; self.supervisor=None; self.last_id=None; self.saved=0; self.status='NOT_STARTED'
        self.reason=None; self.counts=Counter(); self.last_attempt=None; self.last_saved=None
        self.heartbeat=None; self.restarts=0; self.candidate_status=None; self.candidate_reason=None
    def record(self,status,reason):
        if (status,reason)!=(self.status,self.reason):
            log.info('prospective status=%s reason=%s',status,reason)
        self.status,self.reason=status,reason
        self.counts[reason]+=1
    async def step(self, sub, candidate):
        self.last_attempt=datetime.now(timezone.utc).isoformat()
        self.candidate_status=getattr(candidate,'status',None)
        self.candidate_reason=getattr(candidate,'last_no_candidate_reason',None)
        p,reason=inspect_observation(sub,candidate)
        if p is None: self.record('NO_ELIGIBLE_QUOTE',reason); return
        identity=digest(p)
        if identity==self.last_id: self.record('DUPLICATE_SKIPPED','SAME_PAYLOAD'); return
        status=await asyncio.wait_for(persist(p),timeout=40)
        self.record(status,status)
        if status=='READBACK_VERIFIED':
            self.last_id=identity; self.saved+=1; self.last_saved=datetime.now(timezone.utc).isoformat()
    async def run(self, snapshot,candidate):
        while True:
            self.heartbeat=time.monotonic()
            try: await self.step(snapshot(),candidate)
            except Exception as exc: self.record('COLLECTION_ERROR',type(exc).__name__)
            self.heartbeat=time.monotonic()
            await asyncio.sleep(5)
    async def supervise(self,snapshot,candidate):
        while True:
            if self.task is None or self.task.done():
                if self.task is not None:
                    if not self.task.cancelled(): self.task.exception()
                    self.restarts+=1
                self.task=asyncio.create_task(self.run(snapshot,candidate))
            await asyncio.sleep(5)
    def start(self,snapshot,candidate):
        if self.supervisor is None or self.supervisor.done():
            self.supervisor=asyncio.create_task(self.supervise(snapshot,candidate))
    async def stop(self):
        for task in (self.supervisor,self.task):
            if task:
                task.cancel()
                with suppress(asyncio.CancelledError): await task
        self.supervisor=self.task=None
    def report(self):
        return dict(build=BUILD,research_only=True,automatic_trading=False,decision='NO_TRADE',signal_ready=False,strategy_validated=False,collection_status=self.status,worker_running=self.task is not None and not self.task.done(),process_verified_observations=self.saved,exchange_timestamp_verified=False,historical_bid_ask_availability='UNVERIFIED',confidence_calibrated=False,major_move_alert_enabled=False,collection_reason=self.reason,process_reason_counts=dict(self.counts),last_attempt_utc=self.last_attempt,last_verified_storage_utc=self.last_saved,heartbeat_age_seconds=None if self.heartbeat is None else round(time.monotonic()-self.heartbeat,2),worker_restarts=self.restarts,candidate_status=self.candidate_status,candidate_reason=self.candidate_reason,supervisor_running=self.supervisor is not None and not self.supervisor.done(),counters_scope='CURRENT_PROCESS_ONLY')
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
