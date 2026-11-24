from strategy_comparison_r1 import compare, RULES
from test_strategy_research_r1 import data

def test_rules_and_safety():
    r=compare(data()); assert set(r['comparison'])==set(RULES); assert r['decision']=='NO_TRADE' and not r['strategy_validated']; assert r['comparison']['baseline']['observations']==10

def test_partitions_and_subsets():
    r=compare(data())
    for k,d in r['comparison'].items():
        assert d['observations']==r['development'][k]['observations']+r['holdout'][k]['observations']
        assert d['observations']<=r['comparison']['baseline']['observations']
        assert d['observations']==d['correct']+d['wrong']+d['flat']

def test_empty():
    r=compare({}); assert not r['sample_target_met']; assert r['holdout_start'] is None; assert r['comparison']['baseline']['directional_hit_rate'] is None
