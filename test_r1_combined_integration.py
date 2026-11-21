from datetime import date
from manual_signal_engine import assess
from test_manual_signal_engine import frames, chain

def test_fastapi_date_object_accepted():
    result = assess(frames(), chain(), date(2099,11,19))
    assert 'INVALID_EXPIRY_TYPE' not in result['blockers']
    assert result['decision'] == 'NO_TRADE'
    assert result['indicative_scenario']['executable'] is False

def test_expired_contract_is_not_selected():
    result = assess(frames(), chain(), date(2020,11,19))
    assert 'EXPIRED_OPTION_CONTRACT' in result['blockers']
    assert result['strike'] is None
    assert result['entry'] is None
