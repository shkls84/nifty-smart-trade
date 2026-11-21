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
