"""Read-only multi-session warmup and independently sourced 5m/15m comparison.

A REST response is not proof of exchange correctness. Missing or mismatched
comparison bars keep the independent-reconciliation gate closed.
"""
from datetime import datetime, timezone
from math import isclose
from mtf_engine import build_timeframes
from candle_quality import audit_candles


def _index(bars):
    return {datetime.fromisoformat(b['timestamp'].replace('Z', '+00:00')).astimezone(timezone.utc).isoformat(): b for b in bars}


def compare_bars(aggregated, direct, interval, now=None):
    """Compare matching closed OHLC buckets, rejecting missing direct bars."""
    left = _index(aggregated)
    audited = audit_candles(direct, interval, now=now)
    right = _index(audited['bars'])
    matches = 0
    mismatches = []
    for ts, bar in left.items():
        other = right.get(ts)
        if other is None:
            mismatches.append({'timestamp': ts, 'reason': 'DIRECT_BAR_MISSING'})
        elif not all(isclose(float(bar[k]), float(other[k]), rel_tol=0, abs_tol=0.011)
                     for k in ('open', 'high', 'low', 'close')):
            mismatches.append({'timestamp': ts, 'reason': 'OHLC_MISMATCH'})
        else:
            matches += 1
    verified = bool(left) and matches == len(left) and not audited['quality_flags']
    return {'verified': verified, 'aggregated_count': len(left),
            'direct_count': len(right), 'matched_count': matches,
            'mismatch_count': len(mismatches), 'mismatches': mismatches[:10],
            'direct_quality_flags': audited['quality_flags']}


def build_warmup(one_minute_sessions, direct_five=None, direct_fifteen=None, now=None):
    """Session data oldest-first; do not fabricate missing bars or sessions."""
    now = now or datetime.now(timezone.utc)
    combined = [b for session in one_minute_sessions for b in session]
    result = build_timeframes(combined, now=now)
    result['warmup'] = {'session_count': len(one_minute_sessions),
                        'input_1m_count': len(combined),
                        'complete_5m': result['timeframes']['5']['complete_count'],
                        'complete_15m': result['timeframes']['15']['complete_count']}
    comparison = {}
    for period, direct in (('5', direct_five), ('15', direct_fifteen)):
        comparison[period] = (compare_bars(result['timeframes'][period]['candles'], direct,
                                          int(period), now=now) if direct is not None else
                              {'verified': False, 'reason': 'DIRECT_HISTORY_UNAVAILABLE'})
    result['reconciliation'] = comparison
    result['independently_reconciled'] = all(x['verified'] for x in comparison.values())
    result['source'] = 'upstox_rest_multisession_1m_aggregated'
    result['research_only'] = True
    result['decision'] = 'NO_TRADE'
    result['signal_enabled'] = False
    return result
