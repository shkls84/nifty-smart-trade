import asyncio
import time
from fastapi.testclient import TestClient
import main
import option_subscription as m
from test_option_depth_decoder_r1 import frame


def test_real_snapshot_receipt_and_generation(monkeypatch):
    monkeypatch.setattr(m, 'market_open', lambda: True)
    s=m.OptionSubscription(); s.select('NSE_FO|64489'); s.status='connected'
    s.connection_started_monotonic=time.monotonic()
    s.production_guard.subscribe(s.key,s.generation)
    assert s.observe_frame(frame(),expected_key=s.key,generation=s.generation)
    r=s.snapshot()
    assert r['depth_current_generation_matches'] and r['websocket_receipt_at_utc']
    assert 0 <= r['websocket_receipt_age_seconds'] <= 10 and r['depth_safe_to_display']
    assert not r['quote_verified'] and r['decision']=='NO_TRADE'
    s.select(None)
    assert not s.snapshot()['depth_current_generation_matches'] and s.snapshot()['websocket_receipt_at_utc'] is None


def test_read_only_failure_preserves_worker(monkeypatch):
    async def fail(*args,**kwargs): raise RuntimeError('simulated')
    monkeypatch.setattr(main,'_manual_signal_diagnostics',fail)
    def forbidden(): raise AssertionError('read-only request invalidated worker')
    monkeypatch.setattr(main.candidate_refresh,'invalidate',forbidden)
    r=TestClient(main.app,raise_server_exceptions=False).get('/api/manual-signal-diagnostics')
    assert r.status_code==500


def test_closed_bbo_endpoint_imports_and_blocks(monkeypatch):
    s=m.OptionSubscription()
    monkeypatch.setattr(m.option_subscription,'snapshot',s.snapshot)
    r=TestClient(main.app).get('/api/option-bbo-evidence-r1')
    assert r.status_code==200
    body=r.json(); assert body['decision']=='NO_TRADE' and not body['verified']
    assert 'provenance_reconnect_evidence' in body
