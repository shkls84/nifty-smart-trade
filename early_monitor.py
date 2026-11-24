"""Read-only early move observations based on audited REST OHLC.

Never authorises CE/PE trades. WebSocket tick candles are not used for
historical calculations. Legacy assess() retained for compatibility.
"""
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from fastapi import APIRouter
from tick_candles import snapshot
from candle_quality import audit_candles

router = APIRouter()
IST = ZoneInfo('Asia/Kolkata')


def assess(data):
    """Legacy sampled-tick diagnostic (not used by the HTTP endpoint)."""
    bars = data.get('bars') or []
    forming = data.get('forming')
    reasons = []
    if not data.get('live'): reasons.append('LIVE_FEED_UNAVAILABLE')
    if not forming: reasons.append('NO_FORMING_CANDLE')
    if len(bars) < 6: reasons.append('INSUFFICIENT_ONE_MINUTE_HISTORY')
    if forming and forming.get('tick_count', 0) < 3: reasons.append('INSUFFICIENT_TICKS')
    age = data.get('age_seconds')
    if age is None or age > 5: reasons.append('TICK_STALE_OR_UNKNOWN')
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
            except (ValueError, TypeError, KeyError): reasons.append('INVALID_CANDLE_DATA')
    return {'status': 'BLOCKED' if reasons else 'OBSERVATION_ONLY',
            'early_move_observation': ('ABOVE_PREVIOUS_5M_HIGH' if metrics and metrics['above_previous_5m_high'] else
                                       'BELOW_PREVIOUS_5M_LOW' if metrics and metrics['below_previous_5m_low'] else
                                       'NO_BREAKOUT_OBSERVED') if not reasons else None,
            'metrics': metrics, 'blocking_reasons': reasons, 'decision': 'NO_TRADE',
            'research_only': True, 'signal_enabled': False,
            'warning': 'Sampled index ticks are not sufficient for CE/PE entry, stop loss or targets.'}


def assess_verified_history(report, live_snapshot=None, now=None):
    """Evaluate ONLY closed, validated exchange/API OHLC bars.

    The latest closed 1m bar is compared against the preceding five closed bars;
    never use a forming bar or future values. A stale market/feed blocks results.
    """
    now = now or datetime.now(timezone.utc)
    bars = report.get('bars') or []
    reasons = list(report.get('quality_flags') or [])
    if len(bars) < 30 and 'INSUFFICIENT_HISTORY' not in reasons:
        reasons.append('INSUFFICIENT_ONE_MINUTE_HISTORY')
    if report.get('session_gaps') and 'SESSION_GAPS' not in reasons:
        reasons.append('SESSION_GAPS')
    if bars:
        last = datetime.fromisoformat(bars[-1]['timestamp'].replace('Z', '+00:00'))
        if last.tzinfo is None or (now-last).total_seconds() > 180 or (now-last).total_seconds() < 0:
            reasons.append('HISTORICAL_CANDLES_STALE')
    else:
        reasons.append('NO_CLOSED_CANDLES')
    local = now.astimezone(IST)
    from readiness_r1 import regular_session_open
    if not regular_session_open(now):
        reasons.append('OUTSIDE_NSE_SESSION')
    if live_snapshot is not None:
        if not live_snapshot.get('live'):
            reasons.append('LIVE_FEED_UNAVAILABLE')
        age = live_snapshot.get('age_seconds')
        if age is None or age > 5:
            reasons.append('TICK_STALE_OR_UNKNOWN')
    metrics = None
    if len(bars) >= 6:
        previous, latest = bars[-6:-1], bars[-1]
        hi = max(float(b['high']) for b in previous)
        lo = min(float(b['low']) for b in previous)
        close = float(latest['close'])
        metrics = {'previous_5m_high': hi, 'previous_5m_low': lo,
                   'last_closed_timestamp': latest['timestamp'],
                   'last_closed_open': float(latest['open']), 'last_closed_close': close,
                   'last_closed_change_points': round(close-float(latest['open']), 2),
                   'last_closed_range_points': round(float(latest['high'])-float(latest['low']), 2),
                   'above_previous_5m_high': close > hi,
                   'below_previous_5m_low': close < lo,
                   'basis': 'six_closed_exchange_api_1m_candles'}
    reasons = list(dict.fromkeys(reasons))
    observation = None
    if not reasons and metrics:
        observation = ('ABOVE_PREVIOUS_5M_HIGH' if metrics['above_previous_5m_high'] else
                       'BELOW_PREVIOUS_5M_LOW' if metrics['below_previous_5m_low'] else
                       'NO_BREAKOUT_OBSERVED')
    return {'status': 'BLOCKED' if reasons else 'OBSERVATION_ONLY',
            'early_move_observation': observation, 'metrics': metrics,
            'blocking_reasons': reasons, 'decision': 'NO_TRADE',
            'research_only': True, 'signal_enabled': False,
            'source': 'upstox_rest_intraday', 'exchange_ohlc_source': True,
            'independently_reconciled': False, 'persistence_enabled': False,
            'closed_count': len(bars),
            'warning': 'Observation only: OHLC not independently reconciled or persisted; no CE/PE entry, SL or targets.'}


@router.get('/api/early-monitor')
async def early_monitor():
    from main import fetch_candles
    from fastapi import HTTPException
    try:
        payload = await fetch_candles(1)
        report = audit_candles(payload['candles'], 1)
        return assess_verified_history(report, snapshot())
    except HTTPException as exc:
        # Fail closed if historical REST API is rate limited or unavailable.
        return {'status': 'BLOCKED', 'early_move_observation': None, 'metrics': None,
                'blocking_reasons': ['HISTORICAL_API_UNAVAILABLE'],
                'upstream_http_status': exc.status_code,
                'decision': 'NO_TRADE', 'research_only': True, 'signal_enabled': False,
                'warning': 'Verified historical candles unavailable; no trading signal.'}
