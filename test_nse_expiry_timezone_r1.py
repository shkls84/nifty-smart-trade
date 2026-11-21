"""Expiry must be interpreted in the exchange timezone, not UTC."""
from datetime import datetime, timezone
from manual_signal_engine import assess


def test_expiry_is_not_expired_before_midnight_ist():
    now = datetime(2026, 11, 20, 17, 59, tzinfo=timezone.utc)  # 23:29 IST
    r = assess({}, [], '2026-11-20', now)
    assert 'EXPIRED_OPTION_CONTRACT' not in r['blockers']
    assert r['decision'] == 'NO_TRADE'


def test_expiry_is_expired_after_midnight_ist():
    now = datetime(2026, 11, 20, 18, 31, tzinfo=timezone.utc)  # 00:01 IST next day
    r = assess({}, [], '2026-11-20', now)
    assert 'EXPIRED_OPTION_CONTRACT' in r['blockers']
    assert r['decision'] == 'NO_TRADE'
