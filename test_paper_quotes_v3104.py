from datetime import date
from paper_quotes import validate_chain_quote

def test_missing_strike_is_blocked():
    r = validate_chain_quote([], 'CE', 25000, date(2099,1,1))
    assert not r['quote_usable']

def test_plausible_quote_not_verified_without_exchange_timestamp():
    rows = [{'strike_price':25000, 'call_options':{'market_data':{'bid_price':100,'ask_price':101,'volume':500,'oi':1000}}}]
    r = validate_chain_quote(rows, 'CE', 25000, date(2099,1,1))
    assert not r['quote_usable'] and not r['quote_verified']
    assert r['spread_pct'] < 3
    assert 'EXCHANGE_QUOTE_TIMESTAMP_UNVERIFIED' in r['reasons']

def test_wide_spread_and_zero_volume_blocked():
    rows = [{'strike_price':25000, 'put_options':{'market_data':{'bid_price':90,'ask_price':110,'volume':0,'oi':0}}}]
    r = validate_chain_quote(rows, 'PE', 25000, date(2099,1,1))
    assert {'WIDE_SPREAD','NO_VOLUME','NO_OPEN_INTEREST'}.issubset(r['reasons'])
