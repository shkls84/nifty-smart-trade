from datetime import datetime,timedelta,timezone
from strategy_patterns_r1 import shapes,RULES
from strategy_comparison_r1 import compare
from test_strategy_research_r1 import data

def bars(values):
    t=datetime(2026,1,1,tzinfo=timezone.utc)
    return [(t+timedelta(minutes=5*i),dict(zip(('open','high','low','close'),v))) for i,v in enumerate(values)]

def test_engulfing_and_gap():
    b=bars([(105,106,100,101),(100,107,99,106)])
    assert 'engulfing' in shapes(b,5)[0]
    b[0]=(b[0][0]-timedelta(days=1),b[0][1]); assert 'engulfing' not in shapes(b,5)[0]

def test_wicks():
    assert 'hammer_shooting' in shapes(bars([(105,107,95,106)]),5)[0]
    assert 'hammer_shooting' in shapes(bars([(105,115,103,104)]),5)[1]

def test_partitions():
    r=compare(data()); p=r['pattern_research']; assert set(p['all'])==set(RULES)
    for k,v in p['all'].items():
        assert v['observations']==p['development'][k]['observations']+p['holdout'][k]['observations']
        assert v['observations']<=r['comparison']['baseline']['observations']
    assert r['decision']=='NO_TRADE' and p['prospective_validation_required']
