"""Live observation must not be mislabeled as missing or as certified."""
from fastapi.testclient import TestClient
from main import app
from option_subscription import option_subscription

KEY = 'NSE_FO|64478'

def snapshot(**updates):
    result = {'instrument_key': KEY, 'connection': 'connected',
              'feed_seen': True, 'depth_decoded': True,
              'observed_top_book': {'instrument_key': KEY, 'bid': 80.25, 'ask': 80.35},
              'market_session_open_at_snapshot': True, 'depth_safe_to_display': True}
    result.update(updates)
    return result

def check(**updates):
    original = option_subscription.snapshot
    try:
        option_subscription.snapshot = lambda: snapshot(**updates)
        return TestClient(app).get('/api/option-depth-correlation-status').json()
    finally:
        option_subscription.snapshot = original

def test_decoded_depth_no_false_missing_or_key_mismatch():
    body = check()
    for reason in ('WEBSOCKET_OPTION_DEPTH_MISSING', 'OPTION_CONTRACT_KEY_MISMATCH',
                   'WEBSOCKET_BID_ASK_INVALID', 'REST_BID_ASK_INVALID'):
        assert reason not in body['blockers']
    assert body['evidence_status'] == 'DEPTH_OBSERVED_UNVERIFIED'
    assert 'REST_BID_ASK_INVALID' in body['checks_not_yet_observable']
    assert body['quote_verified'] is False and body['decision'] == 'NO_TRADE'

def test_mismatched_contract_is_real_blocker():
    body = check(observed_top_book={'instrument_key': 'NSE_FO|WRONG', 'bid': 80, 'ask': 81})
    assert 'OPTION_CONTRACT_KEY_MISMATCH' in body['blockers']

def test_crossed_book_is_invalid():
    body = check(observed_top_book={'instrument_key': KEY, 'bid': 82, 'ask': 81})
    assert 'WEBSOCKET_BID_ASK_INVALID' in body['blockers']

def test_missing_feed_is_pending_not_mismatch():
    body = check(feed_seen=False, depth_decoded=False, observed_top_book=None)
    assert 'WEBSOCKET_OPTION_DEPTH_MISSING' in body['blockers']
    assert 'OPTION_CONTRACT_KEY_MISMATCH' not in body['blockers']

def test_market_closed_remains_blocked():
    body = check(market_session_open_at_snapshot=False, depth_safe_to_display=False)
    assert 'MARKET_SESSION_NOT_VERIFIED_OPEN' in body['blockers']
    assert body['decision'] == 'NO_TRADE'
