from datetime import datetime,timedelta,timezone
import pytest
from strategy_dynamic_r1 import levels,replay,status

def bars():
    t=datetime(2026,11,17,4,0,tzinfo=timezone.utc)
    return [(t+timedelta(minutes=i),(100,104,96,100)) for i in range(20)]

def test_dynamic():
    b=bars(); a=levels(b[:15],100); c=levels(b[:15],200,2,4)
    assert a['targets']==[108,116,124] and c['stop_pct']==4
    assert not status()['fixed_target_percentages']

def test_no_future_leak():
    b=bars(); a=replay(b,b[15][0],1,0,0); b[16]=(b[16][0],(100,1000,1,100)); c=replay(b,b[15][0],1,0,0)
    assert a['plan']==c['plan'] and c['results'][0]['ambiguous']

def test_invalid():
    b=bars()
    with pytest.raises(ValueError): replay(b,b[15][0],1,0,0,8,5)
    with pytest.raises(ValueError): replay(b[:5]+b[6:],b[15][0],1,0,0)
