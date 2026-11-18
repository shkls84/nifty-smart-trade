from manual_signal_engine import assess

def frames(trend='UPWARD', reconciled=False):
    return {'timeframes': {'5': {'complete_count': 70, 'trend_observation': trend},
                           '15': {'complete_count': 60, 'trend_observation': trend}},
            'quality': {'quality_flags': []}, 'independently_reconciled': reconciled}

def chain(bid=99, ask=100, volume=500):
    return [{'strike_price': 25000, 'underlying_spot_price': 25005,
             'call_options': {'market_data': {'bid_price': bid, 'ask_price': ask, 'volume': volume}},
             'put_options': {'market_data': {'bid_price': bid, 'ask_price': ask, 'volume': volume}}}]

def test_fail_closed_even_good_looking_data():
    r = assess(frames(), chain(), '2026-11-19')
    assert r['decision'] == 'NO_TRADE' and not r['signal_ready']
    assert r['candidate_side'] == 'CE' and r['strike'] == 25000
    assert r['entry'] is None and r['targets'] == []
    assert 'OPTION_QUOTE_FRESHNESS_UNVERIFIED' in r['blockers']

def test_bearish_observation():
    assert assess(frames('DOWNWARD'), chain(), '2026-11-19')['candidate_side'] == 'PE'

def test_invalid_quotes_never_promoted():
    for bid, ask, vol in [(100, 90, 100), (0, 100, 100), (90, 100, 100), (99, 100, 0)]:
        r = assess(frames(), chain(bid, ask, vol), '2026-11-19')
        assert r['decision'] == 'NO_TRADE' and r['strike'] is None

def test_missing_data_never_promoted():
    r = assess({}, [], '2026-11-19')
    assert r['decision'] == 'NO_TRADE' and r['candidate_side'] is None
