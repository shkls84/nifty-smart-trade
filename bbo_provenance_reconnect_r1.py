"""Fail-closed read-only BBO provenance and reconnect observation diagnostics."""
from datetime import datetime, timezone
from threading import Lock

_LOCK = Lock()
_STATE = {'last': None, 'transitions': 0, 'post_transition_fresh_frames': 0, 'rejected_or_unproven': 0}


def _valid_receipt(value):
    if not isinstance(value, str):
        return False
    try:
        dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return dt.tzinfo is not None
    except (ValueError, OverflowError):
        return False


def provenance_and_reconnect(before, after, rows, timing):
    """Only observes state transitions; never treats server receipt as exchange BBO time.

    Does not actively disconnect/reconnect a live broker connection.
    """
    from option_bbo_evidence_r1 import find_rest_contract
    key = after.get('instrument_key')
    found = find_rest_contract(rows, key) if key else None
    md = (found[1].get('market_data') or {}) if found else {}
    # Explicitly enumerate possible metadata, without assuming any is BBO-specific.
    timestamp_fields = {name: md.get(name) for name in ('timestamp', 'last_trade_time', 'ltt', 'exchange_timestamp', 'bid_ask_timestamp') if name in md}
    book = after.get('observed_top_book') or {}
    ws_timestamp_fields = {name: book.get(name) for name in ('exchange_timestamp', 'bid_ask_timestamp', 'timestamp', 'ltt') if name in book}
    identity_stable = bool(key and key == before.get('instrument_key') and
                           after.get('connection_generation') == before.get('connection_generation'))
    fresh = bool(after.get('connection') == 'connected' and
                 after.get('depth_current_generation_matches') is True and
                 after.get('depth_decoded') is True and
                 after.get('selected_feed_liveness_verified') is True and
                 _valid_receipt(after.get('websocket_receipt_at_utc')) and
                 isinstance(after.get('websocket_receipt_age_seconds'), (int, float)) and
                 not isinstance(after.get('websocket_receipt_age_seconds'), bool) and
                 0 <= after['websocket_receipt_age_seconds'] <= 10)
    generation = after.get('connection_generation')
    with _LOCK:
        previous = _STATE['last']
        changed = bool(previous and (previous['key'] != key or previous['generation'] != generation))
        if changed:
            _STATE['transitions'] += 1
        if changed and fresh and key:
            _STATE['post_transition_fresh_frames'] += 1
        if changed and not fresh:
            _STATE['rejected_or_unproven'] += 1
        _STATE['last'] = {'key': key, 'generation': generation}
        counts = {k: _STATE[k] for k in ('transitions', 'post_transition_fresh_frames', 'rejected_or_unproven')}
    blockers = ['EXCHANGE_BBO_TIMESTAMP_PROVENANCE_UNVERIFIED', 'LIVE_RECONNECT_REPLAY_CERTIFICATION_PENDING']
    if not key or not before.get('instrument_key'):
        blockers.append('CONTRACT_UNAVAILABLE_DURING_REST_FETCH')
    elif before.get('instrument_key') != key:
        blockers.append('CONTRACT_CHANGED_DURING_REST_FETCH')
    if before.get('connection_generation') != after.get('connection_generation'):
        blockers.append('CONNECTION_GENERATION_CHANGED_DURING_REST_FETCH')
    elif generation is None or generation == 0:
        blockers.append('CONNECTION_GENERATION_UNAVAILABLE')
    if not fresh:
        blockers.append('FRESH_GENERATION_MATCHED_WS_DEPTH_NOT_ESTABLISHED')
    if not timing.get('timing_observed'):
        blockers.append('RECEIPT_WINDOW_NOT_ESTABLISHED')
    return {
        'research_only': True, 'automatic_trading': False, 'decision': 'NO_TRADE',
        'quote_verified': False, 'exchange_bid_ask_timestamp_verified': False,
        'reconnect_certified': False, 'replay_certified': False,
        'instrument_key': key, 'contract_generation_stable_during_fetch': identity_stable,
        'current_generation_fresh_ws_depth_observed': fresh,
        'rest_timestamp_fields_observed_not_bbo_verified': timestamp_fields,
        'ws_timestamp_fields_observed_not_bbo_verified': ws_timestamp_fields,
        'server_receipt_at_utc_not_exchange_timestamp': after.get('websocket_receipt_at_utc'),
        'observed_state_transition_since_last_diagnostic_call': changed,
        'diagnostic_process_local_counters_not_certification': counts,
        'blockers': blockers,
        'status': 'OBSERVATIONAL_EVIDENCE_ONLY',
        'warning': 'No broker-certified exchange BBO timestamps or controlled reconnect/replay test. No trade authorization.'
    }
