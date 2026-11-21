"""Pending observations must not be misreported as observed failures."""
from fastapi.testclient import TestClient
from main import app
from option_subscription import option_subscription


def test_missing_depth_reports_unobserved_not_mismatch():
    client = TestClient(app)
    original = option_subscription.snapshot
    try:
        option_subscription.snapshot = lambda: {
            'instrument_key': 'NSE_FO|64489', 'connection': 'market_closed',
            'feed_seen': False, 'depth_decoded': False}
        body = client.get('/api/option-depth-correlation-status').json()
        assert body['decision'] == 'NO_TRADE'
        assert body['quote_verified'] is False
        assert body['evidence_status'] == 'DEPTH_NOT_OBSERVED'
        assert 'OPTION_CONTRACT_KEY_MISMATCH' not in body['blockers']
        assert 'WEBSOCKET_BID_ASK_INVALID' not in body['blockers']
        assert 'REST_BID_ASK_INVALID' not in body['blockers']
        assert 'OPTION_CONTRACT_KEY_MISMATCH' in body['checks_not_yet_observable']
        assert 'WEBSOCKET_OPTION_DEPTH_MISSING' in body['blockers']
    finally:
        option_subscription.snapshot = original


def test_unselected_contract_remains_blocked():
    client = TestClient(app)
    original = option_subscription.snapshot
    try:
        option_subscription.snapshot = lambda: {
            'instrument_key': None, 'connection': 'no_candidate',
            'feed_seen': False, 'depth_decoded': False}
        body = client.get('/api/option-depth-correlation-status').json()
        assert 'OPTION_CONTRACT_INSTRUMENT_KEY_NOT_SELECTED' in body['blockers']
        assert body['decision'] == 'NO_TRADE'
    finally:
        option_subscription.snapshot = original
