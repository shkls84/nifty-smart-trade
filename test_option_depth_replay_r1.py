"""Synthetic protobuf replay tests. No exchange connectivity or trading certification."""
import importlib.util
import pathlib
import struct
import sys
import types
import unittest
from unittest.mock import patch


def varint(value):
    out = bytearray()
    while value >= 128:
        out.append((value & 127) | 128)
        value >>= 7
    out.append(value)
    return bytes(out)


def field(number, data):
    return varint((number << 3) | 2) + varint(len(data)) + data


def fixed(number, value):
    return varint((number << 3) | 1) + struct.pack('<d', value)


def fields(data):
    pos = 0
    while pos < len(data):
        tag, pos = readvar(data, pos)
        wire = tag & 7
        if wire == 2:
            length, pos = readvar(data, pos)
            if pos + length > len(data):
                raise ValueError('truncated length')
            yield tag >> 3, wire, data[pos:pos+length]
            pos += length
        elif wire == 1:
            if pos + 8 > len(data):
                raise ValueError('truncated fixed64')
            yield tag >> 3, wire, data[pos:pos+8]
            pos += 8
        else:
            raise ValueError('unsupported wire')


def readvar(data, pos):
    value = 0
    for i in range(10):
        if pos >= len(data):
            raise ValueError('truncated varint')
        b = data[pos]; pos += 1
        value |= (b & 127) << (7*i)
        if b < 128:
            return value, pos
    raise ValueError('varint too long')


def frame(key='NSE_FO|64489', bid=83.3, ask=84.65):
    quote = fixed(2, bid) + fixed(4, ask)
    market_level = field(1, quote)
    market_ff = field(2, market_level)
    full_feed = field(1, market_ff)
    feed = field(2, full_feed)
    entry = field(1, key.encode()) + field(2, feed)
    return field(2, entry)


stream = types.ModuleType('upstox_stream')
stream._fields = fields
with patch.dict(sys.modules, {'upstox_stream': stream}):
    spec = importlib.util.spec_from_file_location('option_depth_decoder_replay', pathlib.Path(__file__).with_name('option_depth_decoder.py'))
    decoder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(decoder)


class DepthReplayTests(unittest.TestCase):
    def test_valid_selected_contract_observation_not_verified(self):
        got = decoder.decode_option_top_book(frame(), 'NSE_FO|64489')
        self.assertEqual(got['bid'], 83.3)
        self.assertEqual(got['ask'], 84.65)
        self.assertFalse(got['exchange_bid_ask_timestamp_verified'])
        self.assertEqual(got['decision'], 'NO_TRADE')

    def test_repeated_depth_levels_return_first_level(self):
        quotes = field(1, fixed(2, 83.3) + fixed(4, 84.65)) + field(1, fixed(2, 82.5) + fixed(4, 85.0))
        raw = field(2, field(1, b'NSE_FO|64489') + field(2, field(2, field(1, field(2, quotes)))))
        got = decoder.decode_option_top_book(raw, 'NSE_FO|64489')
        self.assertEqual((got['bid'], got['ask']), (83.3, 84.65))
        self.assertEqual(got['decision'], 'NO_TRADE')

    def test_other_contract_rejected(self):
        self.assertIsNone(decoder.decode_option_top_book(frame('NSE_FO|99999'), 'NSE_FO|64489'))

    def test_crossed_book_rejected(self):
        self.assertIsNone(decoder.decode_option_top_book(frame(bid=90, ask=80), 'NSE_FO|64489'))

    def test_zero_bid_rejected(self):
        self.assertIsNone(decoder.decode_option_top_book(frame(bid=0), 'NSE_FO|64489'))

    def test_nan_rejected(self):
        self.assertIsNone(decoder.decode_option_top_book(frame(bid=float('nan')), 'NSE_FO|64489'))

    def test_duplicate_selected_entries_rejected(self):
        self.assertIsNone(decoder.decode_option_top_book(frame() + frame(), 'NSE_FO|64489'))

    def test_truncated_frame_rejected(self):
        self.assertIsNone(decoder.decode_option_top_book(frame()[:-3], 'NSE_FO|64489'))

    def test_empty_frame_rejected(self):
        self.assertIsNone(decoder.decode_option_top_book(b'', 'NSE_FO|64489'))


if __name__ == '__main__':
    unittest.main()
