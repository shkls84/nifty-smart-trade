"""Indicator calculations on validated, completed candles; research only."""
from typing import Any


def ema(values: list[float], period: int) -> list[float | None]:
    if period <= 0:
        raise ValueError('period must be positive')
    out: list[float | None] = [None] * len(values)
    if len(values) < period:
        return out
    seed = sum(values[:period]) / period
    out[period - 1] = seed
    alpha = 2 / (period + 1)
    for i in range(period, len(values)):
        seed = alpha * values[i] + (1 - alpha) * seed
        out[i] = seed
    return out


def rsi(values: list[float], period: int = 14) -> float | None:
    if len(values) < period + 1:
        return None
    changes = [values[i] - values[i-1] for i in range(1, len(values))]
    gains = sum(max(v, 0) for v in changes[:period]) / period
    losses = sum(max(-v, 0) for v in changes[:period]) / period
    for v in changes[period:]:
        gains = (gains * (period - 1) + max(v, 0)) / period
        losses = (losses * (period - 1) + max(-v, 0)) / period
    if losses == 0:
        return 100.0 if gains > 0 else 50.0
    return 100 - 100 / (1 + gains / losses)


def patterns(candles: list[dict[str, Any]]) -> list[str]:
    if not candles:
        return []
    x = candles[-1]
    o, h, l, c = (float(x[k]) for k in ('open', 'high', 'low', 'close'))
    if h < max(o,c) or l > min(o,c) or h <= l:
        raise ValueError('Invalid OHLC candle')
    found = []
    if abs(c-o) <= (h-l)*0.1:
        found.append('DOJI')
    if min(o,c)-l >= 2*max(abs(c-o),(h-l)*0.01) and h-max(o,c) <= (h-l)*0.2:
        found.append('HAMMER_SHAPE')
    if len(candles) > 1:
        p = candles[-2]
        po,pc = float(p['open']),float(p['close'])
        if pc < po and c > o and o <= pc and c >= po:
            found.append('BULLISH_ENGULFING')
        if pc > po and c < o and o >= pc and c <= po:
            found.append('BEARISH_ENGULFING')
    return found


def analyze(candles: list[dict[str, Any]]) -> dict[str, Any]:
    closes = [float(x['close']) for x in candles]
    def last(seq):
        return seq[-1] if seq else None
    e9,e21,e50 = (last(ema(closes,p)) for p in (9,21,50))
    macd_line = macd_signal = macd_hist = None
    if len(closes) >= 35:
        a,b = ema(closes,12),ema(closes,26)
        lines = [x-y for x,y in zip(a,b) if x is not None and y is not None]
        macd_line = lines[-1]
        signals = ema(lines,9)
        macd_signal = signals[-1]
        if macd_signal is not None:
            macd_hist = macd_line - macd_signal
    atr14 = None
    if len(candles) >= 15:
        tr = []
        for i in range(1,len(candles)):
            x,p = candles[i],candles[i-1]
            h,l,pc = float(x['high']),float(x['low']),float(p['close'])
            tr.append(max(h-l,abs(h-pc),abs(l-pc)))
        atr14 = sum(tr[-14:])/14
    return {
        'candle_count':len(closes),'last_close':last(closes),
        'ema9':e9,'ema21':e21,'ema50':e50,'rsi14':rsi(closes),
        'macd_line':macd_line,'macd_signal':macd_signal,'macd_histogram':macd_hist,
        'atr14':atr14,'patterns':patterns(candles),
        'decision':'NO_TRADE','trading_ready':False,
        'reason':'Research-only: signal validation, premium liquidity and forward testing pending.'
    }
