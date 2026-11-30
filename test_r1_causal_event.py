from datetime import datetime,timedelta
from strategy_comparison_r1 import event_at,compare
from test_strategy_research_r1 import data

def test_causal_event_parity():
    mtf=data(); expected=compare(mtf)['historical_signal_events']; rows=mtf['timeframes']['5']['candles']; checked=0
    for row in rows[:-1]:
        t=datetime.fromisoformat(row['timestamp'])+timedelta(minutes=5)
        actual=event_at(mtf,t)
        assert [(x['side'],x['spot'],x['rule']) for x in actual]==[(x['side'],x['spot'],x['rule']) for x in expected if datetime.fromisoformat(x['timestamp'])==t]
        checked+=1
    assert checked>0

def test_empty_event():
    assert event_at({},datetime.fromisoformat('2026-11-30T10:45:00+05:30'))==[]
