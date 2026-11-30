from manual_signal_engine import assess

def frames(trend='UPWARD', reconciled=False):
    return {'timeframes': {'5': {'complete_count': 70, 'trend_observation': trend},
                           '15': {'complete_count': 60, 'trend_observation': trend}},
            'quality': {'quality_flags': []}, 'independently_reconciled': reconciled}

def chain(bid=99, ask=100, volume=500):
    return [{'strike_price': 24950, 'underlying_spot_price': 25005,
             'call_options': {'market_data': {'bid_price': bid, 'ask_price': ask, 'volume': volume, 'oi': 1000}},
             'put_options': {'market_data': {'bid_price': bid, 'ask_price': ask, 'volume': volume, 'oi': 1000}}}, {'strike_price': 25000, 'underlying_spot_price': 25005}]

def test_fail_closed_even_good_looking_data():
    r = assess(frames(), chain(), '2099-11-19')
    assert r['decision'] == 'NO_TRADE' and not r['signal_ready']
    assert r['candidate_side'] == 'CE' and r['strike'] == 24950
    assert r['entry'] is None and r['targets'] == []
    assert 'OPTION_QUOTE_FRESHNESS_UNVERIFIED' in r['blockers']

def test_bearish_observation():
    assert assess(frames('DOWNWARD'), chain(), '2099-11-19')['candidate_side'] == 'PE'

def test_invalid_quotes_never_promoted():
    for bid, ask, vol in [(100, 90, 100), (0, 100, 100), (90, 100, 100), (99, 100, 0)]:
        r = assess(frames(), chain(bid, ask, vol), '2099-11-19')
        assert r['decision'] == 'NO_TRADE' and r['strike'] is None

def test_missing_data_never_promoted():
    r = assess({}, [], '2099-11-19')
    assert r['decision'] == 'NO_TRADE' and r['candidate_side'] is None


def test_missing_oi_blocks_candidate_strike():
    rows = chain()
    del rows[0]['call_options']['market_data']['oi']
    r = assess(frames(), rows, '2099-11-19')
    assert r['strike'] is None
    assert 'OPTION_OPEN_INTEREST_MISSING' in r['blockers']
    assert r['decision'] == 'NO_TRADE'

def test_duplicate_atm_strike_blocks_candidate():
    rows = chain()
    rows.append(dict(rows[1]))
    r = assess(frames(), rows, '2099-11-19')
    assert r['strike'] is None
    assert 'ATM_STRIKE_NOT_UNIQUE' in r['blockers']

def test_expired_expiry_blocks_diagnostics():
    from datetime import datetime, timezone
    r = assess(frames(), chain(), '2020-01-01', now=datetime(2026, 11, 20, tzinfo=timezone.utc))
    assert 'EXPIRED_OPTION_CONTRACT' in r['blockers']
    assert r['decision'] == 'NO_TRADE'


def test_conflicting_spot_blocks_strike():
    rows = chain()
    other = chain()[0]
    other['strike_price'] = 25100
    other['underlying_spot_price'] = 25200
    rows.append(other)
    r = assess(frames(), rows, '2099-11-19')
    assert r['strike'] is None and 'OPTION_CHAIN_SPOT_INCONSISTENT' in r['blockers']


def test_tied_atm_strikes_not_arbitrarily_selected():
    rows = chain()
    rows[0]['underlying_spot_price'] = 25050
    rows[1]['underlying_spot_price'] = 25050
    other = chain()[0]
    other['strike_price'] = 25100
    other['underlying_spot_price'] = 25050
    rows.append(other)
    r = assess(frames(), rows, '2099-11-19')
    assert r['strike'] is None and 'ATM_STRIKE_NOT_UNIQUE' in r['blockers']


def test_expired_contract_cannot_show_strike():
    from datetime import datetime, timezone
    r = assess(frames(), chain(), '2020-01-01', now=datetime(2026, 11, 20, tzinfo=timezone.utc))
    assert r['strike'] is None and r['entry'] is None


def test_candidate_has_observed_quote_not_actionable_entry():
    r = assess(frames(), chain(), '2099-11-19')
    assert r['strike'] == 24950
    assert r['parameters']['observed_spread_pct'] > 0
    assert r['entry'] is None and r['stop_loss'] is None and not r['targets']
