"""Fail closed on empty/whitespace FO keys without changing broker ID formats."""
import pytest
from option_subscription import OptionSubscription, resolve_contract


def row(key):
    return {'instrument_key': key, 'instrument_type': 'CE',
            'strike_price': 25800, 'expiry': '2026-11-23'}


@pytest.mark.parametrize('bad_key', ['NSE_FO|', 'NSE_FO|  ', 'NSE_FO| 64489', 'NSE_FO|64489\n'])
def test_invalid_broker_key_not_resolved(bad_key):
    assert resolve_contract([row(bad_key)], expiry='2026-11-23', strike=25800, side='CE') is None


@pytest.mark.parametrize('bad_key', ['NSE_FO|', 'NSE_FO|  ', 'NSE_FO| 64489', 'NSE_FO|64489\n'])
def test_invalid_broker_key_not_selected(bad_key):
    sub = OptionSubscription()
    with pytest.raises(ValueError):
        sub.select(bad_key)
    assert sub.snapshot()['decision'] == 'NO_TRADE'
    assert sub.key is None


def test_valid_broker_key_preserved():
    key = 'NSE_FO|64489'
    assert resolve_contract([row(key)], expiry='2026-11-23', strike=25800, side='CE') == key
    sub = OptionSubscription()
    sub.select(key)
    assert sub.snapshot()['instrument_key'] == key
    assert sub.snapshot()['quote_verified'] is False


def test_duplicate_rows_still_fail_closed():
    key = 'NSE_FO|64489'
    assert resolve_contract([row(key), row(key)], expiry='2026-11-23', strike=25800, side='CE') is None
