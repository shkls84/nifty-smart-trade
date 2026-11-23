import struct
from option_depth_decoder import decode_option_top_book
from option_subscription import OptionSubscription

def v(n):
    out = bytearray()
    while n > 127:
        out.append((n & 127) | 128); n >>= 7
    return bytes(out + bytes([n]))

def b(n, x): return v(n * 8 + 2) + v(len(x)) + x

def d(n, x): return v(n * 8 + 1) + struct.pack('<d', x)

def frame(key='NSE_FO|64489', bid=83.3, ask=84.65):
    quote = d(2, bid) + d(4, ask)
    return b(2, b(1, key.encode()) + b(2, b(2, b(1, b(2, b(1, quote))))))

def test_valid_bbo_is_observation_only():
    r = decode_option_top_book(frame(), 'NSE_FO|64489')
    assert r['bid'] == 83.3 and r['ask'] == 84.65
    assert not r['exchange_bid_ask_timestamp_verified'] and r['decision'] == 'NO_TRADE'

def test_wrong_contract_and_crossed_quotes_rejected():
    assert decode_option_top_book(frame(), 'NSE_FO|other') is None
    assert decode_option_top_book(frame(ask=80), 'NSE_FO|64489') is None

def test_truncated_and_nonbinary_rejected():
    assert decode_option_top_book(b'\x12\xff', 'NSE_FO|64489') is None
    assert decode_option_top_book('bad', 'NSE_FO|64489') is None

def test_new_contract_clears_old_depth():
    sub = OptionSubscription()
    sub.select('NSE_FO|64489')
    sub.last_depth = {'bid': 10}
    sub.select('NSE_FO|other')
    assert sub.last_depth is None


def test_full_depth_multiple_levels_selects_first_best_quote():
    quote1 = d(2, 100.0) + d(4, 100.5)
    quote2 = d(2, 99.5) + d(4, 101.0)
    level = b(1, quote1) + b(1, quote2)
    raw = b(2, b(1, b'NSE_FO|64489') + b(2, b(2, b(1, b(2, level)))))
    result = decode_option_top_book(raw, 'NSE_FO|64489')
    assert result is not None
    assert result['bid'] == 100.0 and result['ask'] == 100.5
    assert result['decision'] == 'NO_TRADE'
    assert result['exchange_bid_ask_timestamp_verified'] is False

def test_multiple_selected_feed_entries_rejected_even_with_depth():
    raw = frame() + frame()
    assert decode_option_top_book(raw, 'NSE_FO|64489') is None

def test_malformed_first_level_cannot_fall_back_to_deeper_level():
    quote1 = d(2, 105.0) + d(4, 100.0)
    quote2 = d(2, 99.0) + d(4, 101.0)
    level = b(1, quote1) + b(1, quote2)
    raw = b(2, b(1, b'NSE_FO|64489') + b(2, b(2, b(1, b(2, level)))))
    assert decode_option_top_book(raw, 'NSE_FO|64489') is None
