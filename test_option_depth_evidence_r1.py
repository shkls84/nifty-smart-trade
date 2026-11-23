"""Fail-closed tests for receipt/generation evidence and replay lifecycle."""
from datetime import datetime, timezone
from fastapi.testclient import TestClient
from main import app
from option_subscription import OptionSubscription, option_subscription

KEY = 'NSE_FO|64478'

def endpoint(**changes):
    snap = dict(instrument_key=KEY, connection='connected', feed_seen=True, depth_decoded=True,
        observed_top_book=dict(instrument_key=KEY, bid=100, ask=100.2),
        market_session_open_at_snapshot=True, depth_safe_to_display=True,
        websocket_receipt_at_utc='2026-11-23T05:21:00+00:00',
        websocket_receipt_age_seconds=0.4, depth_current_generation_matches=True)
    snap.update(changes)
    old = option_subscription.snapshot
    try:
        option_subscription.snapshot = lambda: snap
        return TestClient(app).get('/api/option-depth-correlation-status').json()
    finally:
        option_subscription.snapshot = old

def test_receipt_observable_not_exchange_verified():
    r = endpoint()
    assert r['websocket_receipt_evidence']['receipt_fresh']
    assert not r['websocket_receipt_evidence']['exchange_timestamp_verified']
    assert r['rest_websocket_correlation']['verified'] is False
    assert r['decision'] == 'NO_TRADE' and not r['quote_verified']
    assert 'WEBSOCKET_RECEIPT_TIME_MISSING_OR_STALE' not in r['blockers']

def test_missing_receipt_is_blocked():
    r = endpoint(websocket_receipt_at_utc=None)
    assert 'WEBSOCKET_RECEIPT_TIME_MISSING_OR_STALE' in r['blockers']

def test_stale_receipt_is_blocked():
    r = endpoint(websocket_receipt_age_seconds=11)
    assert 'WEBSOCKET_RECEIPT_TIME_MISSING_OR_STALE' in r['blockers']

def test_generation_mismatch_is_blocked():
    r = endpoint(depth_current_generation_matches=False)
    assert 'CONNECTION_GENERATION_UNVERIFIED' in r['blockers']

def test_reconnect_never_inherits_old_depth():
    sub = OptionSubscription()
    sub.select(KEY)
    sub.status = 'connected'
    sub.last_depth = {'instrument_key': KEY, 'bid': 10, 'ask': 11}
    sub.last_depth_generation = sub.generation
    sub.received_at = 1795411260.0
    sub.select('NSE_FO|OTHER')
    assert sub.last_depth is None and sub.last_depth_generation is None
    assert not sub.snapshot()['depth_current_generation_matches']

def test_live_replay_not_falsely_certified():
    r = endpoint()
    assert r['reconnect_replay_certification']['certified'] is False
    assert 'LIVE_REPLAY_AND_RECONNECT_TEST_PENDING' in r['blockers']
