import pytest
from indicative_levels import build
from manual_signal_engine import assess
from test_manual_signal_engine import frames, chain


def test_three_research_levels_and_safety():
    s = build(100, 99)
    assert s['illustrative_stop'] == 94
    assert s['illustrative_targets'] == [106, 109, 112]
    assert not s['executable']


def test_no_trade_even_with_scenario():
    result = assess(frames(), chain(), '2099-11-19')
    assert result['indicative_scenario']['illustrative_stop'] == 94
    assert result['entry'] is None and result['stop_loss'] is None and result['targets'] == []
    assert result['decision'] == 'NO_TRADE' and not result['signal_ready']


@pytest.mark.parametrize('bid,ask', [(101, 100), (0, 100), (float('nan'), 100), (99, float('inf'))])
def test_reject_bad_quotes(bid, ask):
    with pytest.raises(ValueError):
        build(ask, bid)


@pytest.mark.parametrize('sl', [4.9, 8.1, float('nan')])
def test_reject_bad_stop(sl):
    with pytest.raises(ValueError):
        build(100, 99, sl_pct=sl)
