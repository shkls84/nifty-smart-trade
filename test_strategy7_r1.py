from datetime import date,timedelta
from strategy_comparison_r1 import advanced,compare
from test_strategy_research_r1 import data

def test_breakdowns():
    r=compare(data()); a=r['advanced_research']
    for k,v in r['comparison'].items():
        assert sum(x[k]['observations'] for x in a['side'].values())==v['observations']
        assert sum(x[k]['observations'] for x in a['prior_15m_regime'].values())==v['observations']
    assert not a['confidence_calibrated'] and not r['strategy_validated']

def test_windows():
    days=[date(2026,1,1)+timedelta(days=i) for i in range(90)]
    a=advanced([(d,1,'bullish','baseline',1) for d in days],days)
    assert len(a['walk_forward_fixed_rules'])==6
    for w in a['walk_forward_fixed_rules']:
        assert w['development_end']<w['evaluation_start']
        assert w['development']['baseline']['observations']==30
        assert w['evaluation']['baseline']['observations']==10
