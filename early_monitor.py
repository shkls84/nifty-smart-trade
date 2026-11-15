"""Read-only early move diagnostic, not a trading signal."""
from datetime import datetime, timezone
from fastapi import APIRouter
from tick_candles import snapshot

router = APIRouter()


def assess(data):
    bars = data.get('bars') or []
    forming = data.get('forming')
    reasons = []
    if not data.get('live'):
        reasons.append('LIVE_FEED_UNAVAILABLE')
    if not forming:
        reasons.append('NO_FORMING_CANDLE')
    if len(bars) < 6:
        reasons.append('INSUFFICIENT_ONE_MINUTE_HISTORY')
    if forming and forming.get('tick_count', 0) < 3:
        reasons.append('INSUFFICIENT_TICKS')
    age = data.get('age_seconds')
    if age is None or age > 5:
        reasons.append('TICK_STALE_OR_UNKNOWN')
    metrics = None
    if forming and len(bars) >= 6:
        previous = [b for b in bars if b.get('start_ms') != forming.get('start_ms')][-5:]
        if len(previous) >= 5:
            try:
                high = max(float(b['high']) for b in previous)
                low = min(float(b['low']) for b in previous)
                op = float(forming['open']); last = float(forming['close'])
                rng = max(0.0, float(forming['high']) - float(forming['low']))
                metrics = {'previous_5m_high': high, 'previous_5m_low': low,
                           'forming_change_points': round(last-op, 2),
                           'forming_range_points': round(rng, 2),
                           'above_previous_5m_high': last > high,
                           'below_previous_5m_low': last < low,
                           'tick_count': forming.get('tick_count', 0)}
            except (ValueError, TypeError, KeyError):
                reasons.append('INVALID_CANDLE_DATA')
    return {'status': 'BLOCKED' if reasons else 'OBSERVATION_ONLY',
            'early_move_observation': ('ABOVE_PREVIOUS_5M_HIGH' if metrics and metrics['above_previous_5m_high'] else
                                       'BELOW_PREVIOUS_5M_LOW' if metrics and metrics['below_previous_5m_low'] else
                                       'NO_BREAKOUT_OBSERVED') if not reasons else None,
            'metrics': metrics, 'blocking_reasons': reasons,
            'decision': 'NO_TRADE', 'research_only': True,
            'signal_enabled': False,
            'warning': 'Sampled index ticks are not sufficient for CE/PE entry, stop loss or targets.'}


@router.get('/api/early-monitor')
async def early_monitor():
    return assess(snapshot())
