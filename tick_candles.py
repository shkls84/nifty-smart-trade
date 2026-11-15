"""In-memory 1-minute NIFTY tick candles. Read-only, one Render process.

A candle built from sampled ticks is NOT an exchange-complete OHLC candle.
Gaps are never fabricated; process restarts reset this cache.
"""
from collections import deque
from datetime import datetime, timezone
from fastapi import APIRouter
from upstox_stream import stream

router = APIRouter()
MAX_BARS = 240
_bars = deque(maxlen=MAX_BARS)
_last_market_ms = None


def ingest(tick):
    global _last_market_ms
    if tick.get('type') != 'tick':
        return
    ts = tick.get('market_time_ms')
    price = tick.get('ltp')
    if not isinstance(ts, int) or not isinstance(price, (int, float)) or isinstance(price, bool) or price <= 0:
        return
    # A delayed or replayed tick must not rewrite the latest bar.
    if _last_market_ms is not None and ts <= _last_market_ms:
        return
    _last_market_ms = ts
    bucket = ts // 60000 * 60000
    if _bars and bucket < _bars[-1]['start_ms']:
        return
    if not _bars or bucket > _bars[-1]['start_ms']:
        _bars.append({'start_ms': bucket, 'timestamp': datetime.fromtimestamp(bucket/1000, timezone.utc).isoformat(),
                      'open': float(price), 'high': float(price), 'low': float(price), 'close': float(price),
                      'tick_count': 1, 'first_tick_ms': ts, 'last_tick_ms': ts})
    else:
        bar = _bars[-1]
        bar['high'] = max(bar['high'], float(price))
        bar['low'] = min(bar['low'], float(price))
        bar['close'] = float(price)
        bar['tick_count'] += 1
        bar['last_tick_ms'] = ts


def snapshot():
    status = stream.snapshot()
    now_ms = int(datetime.now(timezone.utc).timestamp()*1000)
    bars = []
    for bar in _bars:
        item = dict(bar)
        item['forming'] = item['start_ms'] <= now_ms < item['start_ms'] + 60000
        bars.append(item)
    return {'instrument_key': 'NSE_INDEX|Nifty 50', 'interval_minutes': 1,
            'source': 'websocket_sampled_ticks', 'complete_exchange_ohlc': False,
            'live': status['live'], 'connection': status['connection'],
            'age_seconds': status['age_seconds'], 'bars': bars,
            'forming': bars[-1] if bars and bars[-1]['forming'] else None,
            'decision': 'NO_TRADE', 'research_only': True,
            'limitations': ['In-memory; reset on restart', 'Sampled ticks may miss exchange highs/lows',
                            'Missing minutes are not filled', 'Do not use for trade execution']}


@router.get('/api/live-candles')
async def live_candles():
    return snapshot()
