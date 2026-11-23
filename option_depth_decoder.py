"""Conservative Upstox V3 full-feed top-of-book observation.

Protobuf path: FeedResponse.feeds(2) -> Feed.fullFeed(2) ->
FullFeed.marketFF(1) -> MarketFullFeed.marketLevel(2) ->
MarketLevel.bidAskQuote(1) -> Quote(bidP=2, askP=4).

No field in this path proves an exchange BBO update timestamp. Never trade.
"""
import math
import struct
from upstox_stream import _fields


def _nested(buf, number):
    return [v for f, w, v in _fields(buf) if f == number and w == 2]


def _price(buf, number):
    values = [struct.unpack('<d', v)[0] for f, w, v in _fields(buf) if f == number and w == 1]
    return values[0] if len(values) == 1 else None


def decode_option_top_book(payload, instrument_key):
    """Return observed BBO or None; reject ambiguous and malformed messages."""
    if not isinstance(payload, bytes) or not isinstance(instrument_key, str) or not instrument_key.startswith('NSE_FO|'):
        return None
    try:
        matches = []
        for entry in _nested(payload, 2):
            keys = _nested(entry, 1)
            if len(keys) != 1 or keys[0].decode('utf-8') != instrument_key:
                continue
            feeds = _nested(entry, 2)
            if len(feeds) != 1:
                return None
            # A single full-feed contains multiple depth levels. Select the
            # FIRST level (best bid/ask), never require exactly one level.
            # Reject ambiguous multiple selected feed/map entries.
            for full in _nested(feeds[0], 2):
                for market in _nested(full, 1):
                    for level in _nested(market, 2):
                        quotes = _nested(level, 1)
                        if not quotes:
                            continue
                        bid, ask = _price(quotes[0], 2), _price(quotes[0], 4)
                        if (bid is None or ask is None or
                                not all(math.isfinite(v) for v in (bid, ask)) or
                                bid <= 0 or ask < bid):
                            return None
                        matches.append((bid, ask))
        if len(matches) != 1:
            return None
        return {'instrument_key': instrument_key, 'bid': matches[0][0], 'ask': matches[0][1],
                'depth_decoded': True, 'exchange_bid_ask_timestamp_verified': False,
                'research_only': True, 'decision': 'NO_TRADE'}
    except (ValueError, UnicodeError, struct.error, OverflowError):
        return None
