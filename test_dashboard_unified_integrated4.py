from pathlib import Path

def test_main_plan_and_auto_plan_share_one_observation():
    html=Path(__file__).with_name('dashboard.html').read_text()
    assert 'function renderObservedPlan(d)' in html
    assert 'renderObservedPlan(d);' in html
    assert "fetch('/api/auto-trade-plan'" in html
    for field in ('signalType','signalStrike','signalExpiry','signalEntry','signalSL','signalT1','signalT2','signalT3'):
        assert field in html
    assert "[d.entry,d.stop_loss,d.target1,d.target2,d.target3].some(v=>v!=null)" in html
    assert "clearMainPlan('NO TRADE · Automatic plan unavailable.')" in html
