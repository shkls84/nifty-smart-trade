"""Pure indicator calculations; completed candles only."""
from typing import Any


def ema(values: list[float], period: int) -> list[float | None]:
    if period <= 0:
        raise ValueError('period must be positive')
    result: list[float | None] = [None] * len(values)
    if len(values) < period:
        return result
    seed = sum(values[:period]) / period
    result[period - 1] = seed
    alpha = 2 / (period + 1)
    for i in range(period, len(values)):
        seed = alpha * values[i] + (1 - alpha) * seed
        result[i] = seed
    return result


def rsi(values: list[float], period: int = 14) -> float | None:
    if len(values) < period + 1:
        return None
    changes = [values[i] - values[i - 1] for i in range(1, len(values))]
    gains = sum(max(x, 0) for x in changes[:period]) / period
    losses = sum(max(-x, 0) for x in changes[:period]) / period
    for x in changes[period:]:
        gains = (gains * (period - 1) + max(x, 0)) / period
        losses = (losses * (period - 1) + max(-x, 0)) / period
    if losses == 0:
        return 100.0 if gains > 0 else 50.0
    return 100 - 100 / (1 + gains / losses)


def patterns(candles: list[dict[str, Any]]) -> list[str]:
    if not candles:
        return []
    last = candles[-1]
    o, h, l, c = (float(last[k]) for k in ('open', 'high', 'low', 'close'))
    if h < max(o, c) or l > min(o, c) or h < l:
        raise ValueError('Invalid OHLC candle')
    # A legitimate unchanged-price candle has high == low. It is not a pattern.
    if h == l:
        return []
    found = []
    if abs(c - o) <= (h - l) * 0.1:
        found.append('DOJI')
    if (min(o, c) - l) >= 2 * max(abs(c - o), (h - l) * 0.01) and (h - max(o, c)) <= (h - l) * 0.2:
        found.append('HAMMER_SHAPE')
    if len(candles) > 1:
        p = candles[-2]
        po, pc = float(p['open']), float(p['close'])
        if pc < po and c > o and o <= pc and c >= po:
            found.append('BULLISH_ENGULFING')
        if pc > po and c < o and o >= pc and c <= po:
            found.append('BEARISH_ENGULFING')
    return found


def macd_components(closes: list[float]):
    """EMA(12)-EMA(26), signal EMA9 of available MACD values."""
    if len(closes) < 26:
        return None, None, None
    e12, e26 = ema(closes, 12), ema(closes, 26)
    lines = [a-b for a,b in zip(e12,e26) if a is not None and b is not None]
    line = lines[-1]
    signal = ema(lines, 9)[-1] if len(lines) >= 9 else None
    return line, signal, (line-signal if signal is not None else None)


def atr(candles: list[dict[str, Any]], period: int = 14):
    """Wilder ATR; requires period+1 candles for prior-close true ranges."""
    if len(candles) < period + 1:
        return None
    tr = []
    for i in range(1, len(candles)):
        curr, prev = candles[i], candles[i-1]
        high, low, close = float(curr['high']), float(curr['low']), float(prev['close'])
        tr.append(max(high-low, abs(high-close), abs(low-close)))
    value = sum(tr[:period]) / period
    for x in tr[period:]:
        value = (value*(period-1)+x)/period
    return value


def analyze(candles: list[dict[str, Any]]) -> dict[str, Any]:
    closes = [float(x['close']) for x in candles]
    e9, e21, e50 = (ema(closes, p)[-1] if closes else None for p in (9, 21, 50))
    r = rsi(closes)
    macd, signal, histogram = macd_components(closes)
    a14 = atr(candles)
    return {'candle_count': len(closes), 'last_close': closes[-1] if closes else None,
            'ema9': e9, 'ema21': e21, 'ema50': e50, 'rsi14': r,
            'macd_line': macd, 'macd_signal': signal, 'macd_histogram': histogram, 'atr14': a14, 'patterns': patterns(candles),
            'decision': 'NO_TRADE', 'trading_ready': False,
            'reason': 'Initial research build: option premium, liquidity, expiry, and forward testing not validated.'}
