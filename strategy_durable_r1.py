"""Atomic remote session archive, with checksum readback; no order operations."""
import httpx
from supabase_history import config, digest

class RemoteArchive:
    def __init__(self, settings):
        url,key=settings
        self.url=url+'/rest/v1/nst_strategy_sessions'
        self.headers={'apikey':key,'Authorization':'Bearer '+key}
    async def inventory(self,key,days):
        expected={str(d) for d in days}
        if not expected: return set()
        async with httpx.AsyncClient(timeout=25) as c:
            r=await c.get(self.url,headers=self.headers,params={'instrument_key':'eq.'+key,'trading_date':'in.('+','.join(sorted(expected))+')','select':'trading_date','limit':str(len(expected))})
            r.raise_for_status(); rows=r.json()
        dates=[row['trading_date'] for row in rows]
        if len(set(dates))!=len(dates) or not set(dates)<=expected: raise ValueError('Unexpected inventory')
        return set(dates)
    async def load(self,key,day):
        async with httpx.AsyncClient(timeout=25) as c:
            r=await c.get(self.url,headers=self.headers,params={'instrument_key':'eq.'+key,'trading_date':'eq.'+str(day),'select':'payload,sha256','limit':'1'})
            r.raise_for_status(); rows=r.json()
        if not rows: return None
        if len(rows)!=1: raise ValueError('Unexpected archive rows')
        p=rows[0]['payload']
        if digest(p)!=rows[0]['sha256']: raise ValueError('Archive checksum mismatch')
        return p
    async def save(self,key,day,rows):
        async with httpx.AsyncClient(timeout=25) as c:
            r=await c.post(self.url,params={'on_conflict':'instrument_key,trading_date'},headers={**self.headers,'Prefer':'resolution=merge-duplicates,return=minimal'},json=[{'instrument_key':key,'trading_date':str(day),'payload':rows,'sha256':digest(rows)}])
            r.raise_for_status()
        if await self.load(key,day)!=rows: raise ValueError('Archive readback mismatch')
