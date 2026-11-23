"""Read-only timing evidence for REST/WS observations; never authorizes trading."""
from datetime import datetime, timezone
from math import isfinite


def parse_utc(value):
    if not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return dt.astimezone(timezone.utc) if dt.tzinfo else None
    except (ValueError, OverflowError):
        return None


def timing_evidence(before, after, started, ended, *, threshold_seconds=10):
    """Bracket REST fetch and detect changes to the WS generation/contract.

    WS receipt is server-local evidence only, NOT exchange timestamp evidence.
    """
    result = {'rest_fetch_started_at_utc': started.isoformat(),
              'rest_fetch_completed_at_utc': ended.isoformat(),
              'rest_fetch_duration_ms': round(max(0, (ended-started).total_seconds())*1000, 3),
              'ws_before_receipt_at_utc': before.get('websocket_receipt_at_utc'),
              'ws_after_receipt_at_utc': after.get('websocket_receipt_at_utc'),
              'generation_before': before.get('connection_generation'),
              'generation_after': after.get('connection_generation'),
              'contract_before': before.get('instrument_key'),
              'contract_after': after.get('instrument_key'),
              'exchange_timestamp_verified': False, 'reconnect_certified': False,
              'timing_observed': False, 'timing_reasons': []}
    reasons = result['timing_reasons']
    if ended < started:
        reasons.append('INVALID_REST_FETCH_INTERVAL')
    if not before.get('instrument_key') or not after.get('instrument_key'):
        reasons.append('CONTRACT_UNAVAILABLE')
    elif before.get('instrument_key') != after.get('instrument_key'):
        reasons.append('CONTRACT_CHANGED_DURING_FETCH')
    if before.get('connection_generation') != after.get('connection_generation'):
        reasons.append('CONNECTION_GENERATION_CHANGED_DURING_FETCH')
    a, b = parse_utc(before.get('websocket_receipt_at_utc')), parse_utc(after.get('websocket_receipt_at_utc'))
    if a is None or b is None:
        reasons.append('WS_RECEIPT_TIMESTAMP_MISSING')
    else:
        result['ws_receipt_delta_ms'] = round((b-a).total_seconds()*1000, 3)
        result['ws_after_vs_rest_end_ms'] = round((ended-b).total_seconds()*1000, 3)
        if b < a:
            reasons.append('WS_RECEIPT_TIME_MOVED_BACKWARDS')
        if (ended-b).total_seconds() > threshold_seconds or b > ended:
            reasons.append('WS_RECEIPT_OUTSIDE_REST_END_WINDOW')
    if before.get('depth_current_generation_matches') is not True or after.get('depth_current_generation_matches') is not True:
        reasons.append('DEPTH_GENERATION_UNVERIFIED')
    result['timing_observed'] = not reasons
    result['timing_status'] = 'RECEIPT_WINDOW_OBSERVED_UNVERIFIED' if not reasons else 'TIMING_EVIDENCE_BLOCKED'
    result['warning'] = 'Server receipt timing is not exchange BBO timestamp or reconnect certification; NO_TRADE.'
    return result
