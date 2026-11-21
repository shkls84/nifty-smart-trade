"""Contract-generation diagnostics must not leak errors from an older key."""
from option_subscription import OptionSubscription


def test_new_selection_clears_prior_connection_error():
    sub = OptionSubscription()
    sub.select("NSE_FO|64489")
    sub.last_error = "WebSocketReceiveTimeout"
    sub.select("NSE_FO|64490")
    assert sub.snapshot()["last_error_type"] is None
    assert sub.snapshot()["connection"] == "candidate_selected"


def test_reselect_same_key_preserves_diagnostic_error():
    sub = OptionSubscription()
    sub.select("NSE_FO|64489")
    sub.last_error = "WebSocketReceiveTimeout"
    sub.select("NSE_FO|64489")
    assert sub.snapshot()["last_error_type"] == "WebSocketReceiveTimeout"


def test_clearing_selection_clears_previous_error():
    sub = OptionSubscription()
    sub.select("NSE_FO|64489")
    sub.last_error = "WebSocketReceiveTimeout"
    sub.select(None)
    assert sub.snapshot()["last_error_type"] is None
    assert sub.snapshot()["instrument_key"] is None
