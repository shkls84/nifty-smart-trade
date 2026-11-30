from datetime import datetime
from r1_live_context import anchors
import strategy_comparison_r1

def test_anchor_window(monkeypatch):
    monkeypatch.setattr(strategy_comparison_r1,'event_at',lambda m,t:[dict(side='PE',timestamp=t.isoformat()),dict(side='CE',timestamp=t.isoformat())])
    now=datetime.fromisoformat('2026-11-30T10:52:15+05:30')
    assert anchors({},'CE',now)==[]
    assert [e['timestamp'][11:16] for e in anchors({},'PE',now)]==['10:50','10:45']
    assert anchors({},'PE',now.replace(hour=9))==[]
