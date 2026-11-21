"""Feed receipt and decoded book must be separately represented; never certify trading."""
import time
from option_subscription import OptionSubscription


def test_feed_receipt_does_not_imply_decoded_quote():
    sub = OptionSubscription()
    sub.select('NSE_FO|64489')
    sub.status = 'connected'
    sub.feed_received_at = time.time()
    result = sub.snapshot()
    assert result['feed_seen'] is True
    assert result['depth_decoded'] is False
    assert result['observed_top_book'] is None
    assert result['quote_verified'] is False
    assert result['decision'] == 'NO_TRADE'


def test_depth_requires_fresh_receipt_and_connection():
    sub = OptionSubscription()
    sub.select('NSE_FO|64489')
    sub.status = 'connected'
    sub.feed_received_at = time.time() - 20
    sub.received_at = time.time() - 20
    sub.last_depth = {'bid': 83.3, 'ask': 84.65}
    result = sub.snapshot()
    assert result['feed_seen'] is False
    assert result['depth_decoded'] is False
    assert result['observed_top_book'] is None
    sub.status = 'disconnected'
    sub.feed_received_at = time.time()
    sub.received_at = time.time()
    result = sub.snapshot()
    assert result['feed_seen'] is False
    assert result['depth_decoded'] is False


def test_contract_change_invalidates_both_receipt_clocks():
    sub = OptionSubscription()
    sub.select('NSE_FO|64489')
    sub.feed_received_at = time.time()
    sub.received_at = time.time()
    sub.last_depth = {'bid': 83.3}
    sub.select('NSE_FO|64490')
    assert sub.feed_received_at is None
    assert sub.received_at is None
    assert sub.last_depth is None
