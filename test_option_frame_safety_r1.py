"""Deterministic offline checks of frame ownership, invalidation, and NO_TRADE."""
import time
from option_subscription import OptionSubscription
from test_option_depth_decoder_r1 import frame
from test_option_subscription_r1 import _msg

KEY = 'NSE_FO|64489'

def connected():
    sub = OptionSubscription()
    sub.select(KEY)
    sub.status = 'connected'
    assert sub.production_guard.subscribe(KEY, sub.generation)
    return sub

def test_matching_frame_decodes_but_does_not_certify():
    sub = connected()
    assert sub.observe_frame(frame(), expected_key=KEY, generation=sub.generation)
    snap = sub.snapshot()
    assert snap['feed_seen'] and snap['depth_decoded']
    assert snap['observed_top_book']['bid'] == 83.3
    assert snap['quote_verified'] is False and snap['decision'] == 'NO_TRADE'
    assert snap['last_frame_status'] == 'MATCHING_FEED_DEPTH_DECODED_UNVERIFIED'

def test_old_generation_and_old_key_cannot_inject_depth():
    sub = connected()
    gen = sub.generation
    sub.select('NSE_FO|other')
    sub.status = 'connected'
    assert sub.production_guard.subscribe(KEY, sub.generation)
    assert not sub.observe_frame(frame(), expected_key=KEY, generation=gen)
    assert sub.snapshot()['observed_top_book'] is None

def test_undecodable_matching_frame_invalidates_old_depth():
    sub = connected()
    sub.observe_frame(frame(), expected_key=KEY, generation=sub.generation)
    matching_but_not_full_depth = _msg(2, _msg(1, KEY.encode()) + _msg(2, b'payload'))
    assert sub.observe_frame(matching_but_not_full_depth, expected_key=KEY, generation=sub.generation)
    snap = sub.snapshot()
    assert snap['feed_seen'] and not snap['depth_decoded']
    assert snap['observed_top_book'] is None
    assert snap['last_frame_status'] == 'MATCHING_FEED_DEPTH_UNDECODABLE'

def test_unrelated_feed_does_not_overwrite_selected_book():
    sub = connected()
    sub.observe_frame(frame(), expected_key=KEY, generation=sub.generation)
    assert not sub.observe_frame(frame('NSE_FO|other'), expected_key=KEY, generation=sub.generation)
    assert sub.snapshot()['depth_decoded']

def test_stale_receipt_fails_closed():
    sub = connected()
    sub.observe_frame(frame(), expected_key=KEY, generation=sub.generation, now=time.time()-15)
    snap = sub.snapshot()
    assert not snap['feed_seen'] and not snap['depth_decoded']
    assert snap['observed_top_book'] is None

def test_malformed_frame_invalidates_previous_book():
    sub = connected()
    sub.observe_frame(frame(), expected_key=KEY, generation=sub.generation)
    assert not sub.observe_frame(b'\x12\xff', expected_key=KEY, generation=sub.generation)
    assert sub.snapshot()['observed_top_book'] is None
    assert sub.snapshot()['last_frame_status'] == 'MALFORMED_PROTOBUF'

def test_text_frame_does_not_count_as_depth():
    sub = connected()
    assert not sub.observe_frame('text', expected_key=KEY, generation=sub.generation)
    assert not sub.snapshot()['feed_seen']
