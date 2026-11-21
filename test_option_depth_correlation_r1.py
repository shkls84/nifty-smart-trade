from datetime import datetime, timezone, timedelta
from option_depth_correlation import correlate

NOW = datetime(2026, 11, 23, 5, 0, tzinfo=timezone.utc)
REST = {'bid_price': 83.3, 'ask_price': 84.65}
KEY = 'NSE_FO|12345'

def ws(**changes):
    d = dict(instrument_key=KEY, subscription_mode='full', connection_generation=1,
             snapshot_complete=True, received_at=NOW, bid=83.3, ask=84.65)
    d.update(changes)
    return d

def test_matching_is_still_non_executable():
    result = correlate(REST, ws(), expected_instrument_key=KEY, now=NOW)
    assert result['correlation_observed'] is True
    assert result['quote_verified'] is False
    assert result['decision'] == 'NO_TRADE'
    assert 'EXCHANGE_BID_ASK_TIMESTAMP_PROVENANCE_UNVERIFIED' in result['reasons']

def test_wrong_contract_blocked():
    assert 'OPTION_CONTRACT_KEY_MISMATCH' in correlate(REST, ws(instrument_key='OTHER'), expected_instrument_key=KEY, now=NOW)['reasons']

def test_stale_blocked():
    assert 'WEBSOCKET_DEPTH_STALE_OR_FUTURE' in correlate(REST, ws(received_at=NOW-timedelta(seconds=30)), expected_instrument_key=KEY, now=NOW)['reasons']

def test_reconnect_blocked():
    assert 'RECONNECT_REVALIDATION_REQUIRED' in correlate(REST, ws(reconnected=True), expected_instrument_key=KEY, now=NOW)['reasons']

def test_depth_mismatch_blocked():
    assert 'REST_WEBSOCKET_DEPTH_MISMATCH' in correlate(REST, ws(ask=85.1), expected_instrument_key=KEY, now=NOW)['reasons']

def test_missing_depth_blocked():
    assert 'WEBSOCKET_OPTION_DEPTH_MISSING' in correlate(REST, None, expected_instrument_key=KEY, now=NOW)['reasons']

def test_ltp_mode_not_depth():
    assert 'OPTION_DEPTH_SUBSCRIPTION_NOT_VERIFIED' in correlate(REST, ws(subscription_mode='ltpc'), expected_instrument_key=KEY, now=NOW)['reasons']

def test_readiness_endpoint_reports_unsubscribed():
    from fastapi.testclient import TestClient
    from main import app
    client = TestClient(app)
    result = client.get('/api/option-depth-correlation-status')
    assert result.status_code == 200
    body = result.json()
    assert body['option_depth_subscription_active'] is False
    assert body['decision'] == 'NO_TRADE'
    assert 'WEBSOCKET_V3_OPTION_FULL_DEPTH_NOT_SUBSCRIBED' in body['blockers']
