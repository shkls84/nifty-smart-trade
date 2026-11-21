"""Diagnostic counters are observational only and cannot certify a trade."""
from unittest.mock import patch
import option_subscription as module

KEY = 'NSE_FO|64489'

def test_snapshot_closed_has_no_deadline():
    sub = module.OptionSubscription()
    sub.select(KEY)
    data = sub.snapshot()
    assert data['selected_feed_deadline_seconds_remaining'] is None
    assert data['selected_feed_liveness_verified'] is False
    assert data['decision'] == 'NO_TRADE'

def test_unrelated_frames_do_not_reset_deadline():
    sub = module.OptionSubscription()
    sub.select(KEY)
    sub.status = 'connected'
    with patch.object(module.time, 'monotonic', return_value=100):
        sub.connection_started_monotonic = 80
        assert sub.observe_frame(b'\x12\x00', expected_key=KEY, generation=sub.generation) is False
        state = sub.snapshot()
    assert state['unrelated_or_empty_frames'] == 1
    assert state['selected_contract_matching_frames'] == 0
    assert state['seconds_since_selected_feed_or_connect'] == 20
    assert state['selected_feed_deadline_seconds_remaining'] == 10
    assert state['selected_feed_liveness_verified'] is False

def test_reselect_resets_telemetry_and_invalidates_old_frames():
    sub = module.OptionSubscription()
    sub.select(KEY)
    sub.status = 'connected'
    sub.connection_started_monotonic = 5
    old_generation = sub.generation
    sub.observe_frame(b'\x12\x00', expected_key=KEY, generation=old_generation)
    sub.select('NSE_FO|64490')
    state = sub.snapshot()
    assert state['unrelated_or_empty_frames'] == 0
    assert state['selected_feed_deadline_seconds_remaining'] is None
    assert sub.observe_frame(b'\x12\x00', expected_key=KEY, generation=old_generation) is False
    assert state['quote_verified'] is False
