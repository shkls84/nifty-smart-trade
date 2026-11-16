from datetime import date, datetime, timedelta, timezone
from paper_quotes import validate_chain_quote, _parse_exchange_time

FUTURE = date(2099, 1, 1)

def quote(timestamp=None, bid=100, ask=101):
    md = {'bid_price':bid,'ask_price':ask,'volume':100,'oi':200}
    if timestamp is not None: md['quote_timestamp'] = timestamp
    return [{'strike_price':25300,'call_options':{'market_data':md}}]

def test_no_timestamp_fails_closed():
    r=validate_chain_quote(quote(), 'CE',25300,FUTURE)
    assert r['exchange_timestamp'] is None and not r['quote_verified']
    assert 'EXCHANGE_QUOTE_TIMESTAMP_UNVERIFIED' in r['reasons']

def test_invalid_timestamp_fails_closed():
    r=validate_chain_quote(quote('not-a-date'), 'CE',25300,FUTURE)
    assert 'INVALID_EXCHANGE_QUOTE_TIMESTAMP' in r['reasons']

def test_stale_timestamp_fails_closed():
    now=datetime(2026,11,16,5,0,tzinfo=timezone.utc)
    r=validate_chain_quote(quote((now-timedelta(minutes=5)).isoformat()),'CE',25300,FUTURE,observed_at=now)
    assert 'STALE_EXCHANGE_QUOTE' in r['reasons'] and not r['quote_usable']

def test_future_timestamp_fails_closed():
    now=datetime(2026,11,16,5,0,tzinfo=timezone.utc)
    r=validate_chain_quote(quote((now+timedelta(minutes=1)).isoformat()),'CE',25300,FUTURE,observed_at=now)
    assert 'EXCHANGE_TIMESTAMP_IN_FUTURE' in r['reasons']

def test_fresh_but_unverified_provenance_fails_closed():
    now=datetime(2026,11,16,5,0,tzinfo=timezone.utc)
    r=validate_chain_quote(quote(now.isoformat()),'CE',25300,FUTURE,observed_at=now)
    assert 'QUOTE_TIMESTAMP_PROVENANCE_UNVERIFIED' in r['reasons']
    assert not r['quote_verified'] and not r['quote_usable']

def test_naive_time_not_accepted():
    assert _parse_exchange_time('2026-11-16T10:30:00') is None

def test_expired_uses_india_calendar():
    now=datetime(2026,11,16,20,0,tzinfo=timezone.utc)
    r=validate_chain_quote(quote(),'CE',25300,date(2026,11,16),observed_at=now)
    assert 'EXPIRED_CONTRACT' in r['reasons']
