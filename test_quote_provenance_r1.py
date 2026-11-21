from datetime import date, datetime, timezone
from quote_provenance import audit
from paper_quotes import validate_chain_quote


def test_rest_quote_never_claims_exchange_provenance():
    now = datetime(2026, 11, 23, 5, 0, tzinfo=timezone.utc)
    row = {'strike_price': 25800, 'call_options': {'market_data': {
        'bid_price': 83.3, 'ask_price': 84.65, 'volume': 500, 'oi': 1000,
        'last_trade_time': '2026-11-23T04:59:59Z',
        'quote_timestamp': '2026-11-23T04:59:59Z'}}}
    result = validate_chain_quote([row], 'CE', 25800, date(2026, 11, 23), observed_at=now)
    assert result['quote_verified'] is False
    assert result['quote_usable'] is False
    assert result['provenance_audit']['safe_to_trade'] is False
    assert 'QUOTE_TIMESTAMP_PROVENANCE_UNVERIFIED' in result['reasons']
    assert result['provenance_audit']['market_session_open_at_observation'] is True


def test_weekend_receipt_not_live_quote():
    now = datetime(2026, 11, 21, 11, 0, tzinfo=timezone.utc)
    evidence = audit({'last_trade_time': '2026-11-20T10:00:00Z'}, now)
    assert evidence['market_session_open_at_observation'] is False
    assert evidence['last_trade_time_is_bid_ask_timestamp'] is False
    assert evidence['safe_to_trade'] is False


def test_audit_rejects_naive_observation():
    try:
        audit({}, datetime(2026, 11, 23, 10, 0))
    except ValueError:
        pass
    else:
        raise AssertionError('naive timestamps must be rejected')
