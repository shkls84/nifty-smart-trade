"""Read-only explanation of the existing 3-completed-close trend rule.

Does not change signal selection, trade gates or candle aggregation.
"""
from datetime import datetime, timezone


def _frame(frame, reconciliation, now):
    frame = frame if isinstance(frame, dict) else {}
    candles = frame.get('candles') or []
    closes = [x.get('close') for x in candles[-3:] if isinstance(x, dict)]
    last = candles[-1] if candles else {}
    ts = last.get('timestamp') if isinstance(last, dict) else None
    age = None
    try:
        dt = datetime.fromisoformat(ts.replace('Z', '+00:00'))
        if dt.tzinfo is not None:
            age = round((now - dt.astimezone(timezone.utc)).total_seconds(), 3)
    except (AttributeError, TypeError, ValueError):
        pass
    observed = frame.get('trend_observation')
    calculated = ('INSUFFICIENT_DATA' if len(closes) < 3 or any(not isinstance(v, (int, float)) or isinstance(v, bool) for v in closes)
                  else 'UPWARD' if closes[-1] > closes[0] else 'DOWNWARD' if closes[-1] < closes[0] else 'SIDEWAYS')
    analysis = frame.get('analysis') or {}
    keys = ('last_close', 'ema9', 'ema21', 'ema50', 'rsi14', 'macd_line', 'macd_signal', 'macd_histogram', 'atr14', 'patterns')
    return {'trend_observation': observed, 'trend_recomputed': calculated,
            'trend_rule_matches': observed == calculated,
            'trend_rule': 'last completed close versus close two completed bars earlier',
            'last_three_completed_closes': closes,
            'last_completed_candle_timestamp': ts, 'last_candle_start_age_seconds': age,
            'complete_count': frame.get('complete_count', 0),
            'incomplete_groups_excluded': frame.get('incomplete_groups_excluded'),
            'indicators_observational_only': {k: analysis.get(k) for k in keys},
            'reconciliation_verified': reconciliation.get('verified') is True,
            'reconciliation_mismatch_count': reconciliation.get('mismatch_count')}


def build(mtf, now=None):
    now = now or datetime.now(timezone.utc)
    frames = mtf.get('timeframes') or {}
    reconciliations = mtf.get('reconciliation') or {}
    five = _frame(frames.get('5'), reconciliations.get('5') or {}, now)
    fifteen = _frame(frames.get('15'), reconciliations.get('15') or {}, now)
    a, b = five['trend_observation'], fifteen['trend_observation']
    aligned = a == b and a in ('UPWARD', 'DOWNWARD')
    rule_consistent = five['trend_rule_matches'] and fifteen['trend_rule_matches']
    quality = mtf.get('quality') or {}
    flags = quality.get('quality_flags') or []
    reasons = []
    if not aligned:
        reasons.append('TREND_NOT_ALIGNED')
    if not rule_consistent:
        reasons.append('TREND_RECOMPUTATION_MISMATCH')
    if five['complete_count'] < 50 or fifteen['complete_count'] < 50:
        reasons.append('INSUFFICIENT_MULTI_SESSION_WARMUP')
    if flags or quality.get('status') in ('BLOCKED', 'FAILED'):
        reasons.append('CANDLE_QUALITY_NOT_CLEARED')
    if not mtf.get('independently_reconciled') or not all(x['reconciliation_verified'] for x in (five, fifteen)):
        reasons.append('INDEPENDENT_HISTORY_RECONCILIATION_NOT_VERIFIED')
    from readiness_r1 import candle_freshness
    freshness = candle_freshness(mtf, now)
    reasons.extend(freshness['blockers'])
    eligible = not reasons
    return {'research_only': True, 'automatic_trading': False, 'decision': 'NO_TRADE',
            'signal_ready': False, 'trend_aligned': aligned,
            'directional_candidate_eligible_on_trend_and_candle_evidence': eligible,
            'indicative_side_only': ('CE' if a == 'UPWARD' else 'PE') if eligible else None,
            'timeframes': {'5': five, '15': fifteen},
            'candle_quality_flags': flags, 'independently_reconciled': mtf.get('independently_reconciled') is True,
            'eligibility_blockers': reasons, 'candle_freshness': freshness,
            'warning': 'Trend eligibility is not quote verification, a complete signal or trade authorization.'}
