from datetime import datetime
from r1_live_context import anchors
import strategy_comparison_r1
import r1_live_context

def test_anchor_window(monkeypatch):
    monkeypatch.setattr(strategy_comparison_r1,'event_at',lambda m,t:[dict(side='PE',timestamp=t.isoformat()),dict(side='CE',timestamp=t.isoformat())])
    now=datetime.fromisoformat('2026-11-30T10:52:15+05:30')
    monkeypatch.setattr(r1_live_context,'observe',lambda *a: {'filter_passed':True})
    assert [e['timestamp'][11:16] for e in anchors({},'CE',now)]==['10:50']
    monkeypatch.setattr(r1_live_context,'observe',lambda *a: {'filter_passed':False})
    assert anchors({},'CE',now)==[]
    assert [e['timestamp'][11:16] for e in anchors({},'PE',now)]==['10:50','10:45']
    assert anchors({},'PE',now.replace(hour=9))==[]


def test_ce_anchor_age():
    from r1_live_context import combine
    e=dict(side='CE',timestamp='2026-12-02T10:50:00+05:30')
    for minute,expected in [(49,False),(50,True),(54,True),(55,False)]:
        t=f'2026-12-02T10:{minute}:00+05:30'
        r=combine(dict(candidate_side='CE',index_filter_observation=dict(as_of=t),premium_preview=dict(instrument_key='k',as_of=t),option_subscription=dict(instrument_key='k'),event_anchor_candidates=[e]))
        assert r['anchor_match_observed']==expected
        assert not r['signal_ready'] and not r['event_anchor_verified']
