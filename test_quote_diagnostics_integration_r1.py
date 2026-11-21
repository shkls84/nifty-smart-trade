from datetime import datetime, timezone
from manual_signal_engine import assess
from test_manual_signal_engine import frames, chain


def test_signal_exposes_actual_quote_provenance_blockers():
    result = assess(frames(), chain(), '2099-11-19', now=datetime(2099, 11, 19, 5, 0, tzinfo=timezone.utc))
    assert result['decision'] == 'NO_TRADE'
    assert result['entry'] is None
    assert result['quote_diagnostics']['quote_verified'] is False
    assert result['quote_diagnostics']['research_only'] is True
    assert 'EXCHANGE_QUOTE_TIMESTAMP_UNVERIFIED' in result['blockers']
    assert result['quote_diagnostics']['ask'] == 100


def test_duplicate_atm_strikes_do_not_get_verified_quote():
    rows = chain()
    result = assess(frames(), rows + [dict(rows[0])], '2099-11-19')
    assert result['decision'] == 'NO_TRADE'
    assert result['quote_diagnostics'] is None
    assert 'ATM_STRIKE_NOT_UNIQUE' in result['blockers']
