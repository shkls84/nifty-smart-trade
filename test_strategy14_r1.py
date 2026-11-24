from datetime import datetime,date,timedelta
from strategy_premium_r1 import quality,scenario

def test_quality():
    t=datetime.fromisoformat('2026-11-17T09:15:00+05:30')
    rows=[[(t+timedelta(minutes=i)).isoformat(),100,110,90,100] for i in range(-5,380)]
    bars,q=quality(rows,date(2026,11,17))
    assert q['full_session'] and q['outside_session']==10
    assert len(bars)==375
    assert not quality(rows+[rows[5]],date(2026,11,17))[1]['full_session']
    assert not quality(rows[6:],date(2026,11,17))[1]['full_session']

def test_conservative():
    t=datetime.fromisoformat('2026-11-17T09:15:00+05:30')
    results=scenario([(t,(100,120,90,105)),(t+timedelta(minutes=1),(100,110,90,100))],2,1)
    assert len(results)==12 and all(r['reason']=='STOP' and r['ambiguous'] for r in results)
    assert results[0]['net_pnl']==-11
