from datetime import datetime, timezone
from manual_signal_engine import assess


def test_expiry_uses_exchange_local_date_not_utc():
    # 20:00 UTC is already the next calendar day in India.
    now = datetime(2026, 11, 20, 20, 0, tzinfo=timezone.utc)
    result = assess({'timeframes': {'5': {'complete_count': 60, 'trend_observation': 'UPWARD'}, '15': {'complete_count': 60, 'trend_observation': 'UPWARD'}}, 'quality': {'quality_flags': []}, 'independently_reconciled': True}, [], '2026-11-20', now=now)
    assert 'EXPIRED_OPTION_CONTRACT' in result['blockers']
    assert result['decision'] == 'NO_TRADE'
