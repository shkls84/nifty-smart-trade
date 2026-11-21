import asyncio
from option_subscription import resolve_contract, feed_contains_contract, OptionSubscription

ROWS = [dict(expiry='2026-11-23', strike_price=25800, instrument_type='CE', instrument_key='NSE_FO|123')]

def _v(n):
    out = bytearray()
    while n > 127:
        out.append((n & 127) | 128)
        n >>= 7
    return bytes(out + bytes([n]))

def _msg(f, value):
    return _v((f << 3) | 2) + _v(len(value)) + value

def test_contract_exact():
    assert resolve_contract(ROWS, expiry='2026-11-23', strike=25800, side='CE') == 'NSE_FO|123'
    assert resolve_contract(ROWS, expiry='2026-11-23', strike=25800, side='PE') is None
    assert resolve_contract(ROWS, expiry='2026-11-24', strike=25800, side='CE') is None
    assert resolve_contract(ROWS + ROWS, expiry='2026-11-23', strike=25800, side='CE') is None

def test_feed_identity_not_quote():
    feed = _msg(1, b'NSE_FO|123') + _msg(2, b'payload')
    payload = _msg(2, feed)
    assert feed_contains_contract(payload, 'NSE_FO|123')
    assert not feed_contains_contract(payload, 'NSE_FO|456')
    assert not feed_contains_contract(_msg(2, _msg(1, b'NSE_FO|123')), 'NSE_FO|123')

def test_reconnect_invalidates_receipt_and_no_trade():
    sub = OptionSubscription()
    sub.select('NSE_FO|123')
    sub.received_at = 100
    sub.select('NSE_FO|456')
    snapshot = sub.snapshot()
    assert snapshot['feed_seen'] is False
    assert snapshot['quote_verified'] is False
    assert snapshot['decision'] == 'NO_TRADE'
    assert snapshot['connection_generation'] == 2

def test_invalid_key_rejected():
    sub = OptionSubscription()
    try:
        sub.select('NSE_INDEX|Nifty 50')
    except ValueError:
        pass
    else:
        raise AssertionError('index key accepted')
