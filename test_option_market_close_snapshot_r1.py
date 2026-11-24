"""Market close must invalidate displayed option observations without waiting for worker poll."""
import time
from unittest.mock import patch
from option_subscription import OptionSubscription


def _connected_with_recent_depth():
    sub = OptionSubscription()
    sub.select('NSE_FO|64489')
    sub.status = 'connected'
    sub.received_at = time.time()
    sub.feed_received_at = time.time()
    sub.last_depth = {'bid': 100, 'ask': 101}
    sub.last_depth_generation = sub.generation
    assert sub.production_guard.subscribe(sub.key, sub.generation)
    assert sub.production_guard.observe(key=sub.key, generation=sub.generation, bid=100, ask=101)
    sub.connection_started_monotonic = time.monotonic()
    sub.last_matching_monotonic = time.monotonic()
    return sub


def test_snapshot_recent_feed_during_open_market():
    sub = _connected_with_recent_depth()
    with patch('option_subscription.market_open', return_value=True):
        result = sub.snapshot()
    assert result['market_session_open_at_snapshot'] is True
    assert result['depth_safe_to_display'] is True
    assert result['feed_seen'] is True
    assert result['depth_decoded'] is True
    assert result['observed_top_book'] == {'bid': 100, 'ask': 101}
    assert result['selected_feed_liveness_verified'] is True
    assert result['decision'] == 'NO_TRADE'


def test_snapshot_market_close_immediately_hides_recent_depth():
    sub = _connected_with_recent_depth()
    with patch('option_subscription.market_open', return_value=False):
        result = sub.snapshot()
    assert result['market_session_open_at_snapshot'] is False
    assert result['depth_safe_to_display'] is False
    # Raw diagnostic observations are preserved, not authorized for display.
    assert result['quote_verified'] is False
    assert result['decision'] == 'NO_TRADE'


def test_snapshot_market_close_then_reopen_requires_fresh_feed_age():
    sub = _connected_with_recent_depth()
    with patch('option_subscription.market_open', return_value=False):
        assert sub.snapshot()['depth_safe_to_display'] is False
    sub.received_at = time.time() - 20
    sub.feed_received_at = time.time() - 20
    with patch('option_subscription.market_open', return_value=True):
        result = sub.snapshot()
    assert result['feed_seen'] is False
    assert result['depth_decoded'] is False
    assert result['depth_safe_to_display'] is False
