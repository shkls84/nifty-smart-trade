"""Durable, checksum-verified historical premium cache; research only."""
from datetime import date
import httpx
from supabase_history import config, digest
from strategy_premium_r1 import quality

class PremiumArchive:
    def __init__(self, settings):
        url,key=settings
        self.url=url+'/rest/v1/nst_premium_sessions'
        self.headers={'apikey':key,'Authorization':'Bearer '+key}
    async def load(self,key,day):
        async with httpx.AsyncClient(timeout=15) as c:
            r=await c.get(self.url,headers=self.headers,params={'instrument_key':'eq.'+key,'trading_date':'eq.'+str(day),'select':'payload,sha256','limit':'2'})
            r.raise_for_status(); rows=r.json()
        if not rows: return None
        if len(rows)!=1: raise ValueError('duplicate archive')
        p=rows[0]['payload']
        if digest(p)!=rows[0]['sha256'] or not quality(p,day)[1]['full_session']: raise ValueError('invalid archive')
        return p
    async def save(self,key,day,rows):
        if not quality(rows,day)[1]['full_session']: raise ValueError('invalid premium session')
        async with httpx.AsyncClient(timeout=15) as c:
            r=await c.post(self.url,params={'on_conflict':'instrument_key,trading_date'},headers={**self.headers,'Prefer':'resolution=merge-duplicates,return=minimal'},json=[dict(instrument_key=key,trading_date=str(day),payload=rows,sha256=digest(rows))]); r.raise_for_status()
        if await self.load(key,day)!=rows: raise ValueError('readback mismatch')

def configured_archive():
    import os
    settings=config()
    return PremiumArchive(settings) if settings and os.getenv('NST_PREMIUM_ARCHIVE_ENABLED')=='1' else None
