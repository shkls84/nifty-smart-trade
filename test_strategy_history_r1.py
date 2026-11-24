from datetime import date,datetime,timedelta,timezone
from strategy_history_r1 import full_session,collect,IST
import asyncio

def bars(day,n):
    t=datetime.combine(day,datetime.min.time(),IST).replace(hour=9,minute=15)
    return [dict(timestamp=(t+timedelta(minutes=i)).isoformat(),open=100,high=101,low=99,close=100,volume=0) for i in range(0,375,n)]
def test_full():
    d=date(2026,11,23); r=bars(d,5); assert full_session(r,d,5); assert not full_session(r[:-1],d,5); assert not full_session(r[:-1]+r[:1],d,5)
def test_collect():
    d=date(2026,11,23)
    async def fetch(n,day): return {'candles':bars(day,n)}
    r=asyncio.run(collect([d,date(2026,11,24)],fetch,datetime(2026,11,25,tzinfo=timezone.utc)))
    assert r['accepted_sessions']==[str(d)],r
    assert len(r['fetch_failures'])==1 and not r['sample_target_met'] and r['decision']=='NO_TRADE'
