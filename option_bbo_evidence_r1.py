"""Read-only REST/WS observation comparison; NEVER certifies trade quotes."""
from datetime import datetime, timezone
from math import isfinite


def _price(value):
    if isinstance(value, bool):
        return None
    try:
        n = float(value)
        return n if isfinite(n) and n > 0 else None
    except (TypeError, ValueError, OverflowError):
        return None


def find_rest_contract(rows, key):
    """Require exactly one exact broker instrument key; never infer by strike."""
    matches = []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict):
            continue
        for side in ('call_options', 'put_options'):
            contract = row.get(side)
            if isinstance(contract, dict) and contract.get('instrument_key') == key:
                matches.append((side, contract))
    return matches[0] if len(matches) == 1 else None


def compare(before, after, rows, *, observed_at=None, max_receipt_age=10):
    observed_at = observed_at or datetime.now(timezone.utc)
    key = before.get('instrument_key')
    result = {'research_only': True, 'automatic_trading': False, 'decision': 'NO_TRADE',
              'quote_verified': False, 'verified': False, 'observed': False,
              'exchange_bid_ask_timestamp_verified': False,
              'instrument_key': key, 'rest_observed_at_utc': observed_at.isoformat(),
              'status': 'PENDING_COMPARABLE_REST_SNAPSHOT', 'reasons': [],
              'rest_bid': None, 'rest_ask': None, 'ws_bid': None, 'ws_ask': None}
    reasons = result['reasons']
    if not key or before.get('connection') != 'connected':
        reasons.append('OPTION_SUBSCRIPTION_NOT_CONNECTED')
    if (before.get('connection_generation') != after.get('connection_generation')
            or before.get('instrument_key') != after.get('instrument_key')):
        reasons.append('CONTRACT_OR_GENERATION_CHANGED_DURING_REST_FETCH')
    if not (before.get('depth_current_generation_matches') is True and
            after.get('depth_current_generation_matches') is True):
        reasons.append('DEPTH_GENERATION_UNVERIFIED')
    if not (before.get('depth_decoded') is True and after.get('depth_decoded') is True):
        reasons.append('WEBSOCKET_DEPTH_MISSING')
    if not (before.get('market_session_open_at_snapshot') is True and
            after.get('market_session_open_at_snapshot') is True):
        reasons.append('MARKET_SESSION_NOT_VERIFIED_OPEN')
    age = after.get('websocket_receipt_age_seconds')
    if isinstance(age, bool) or not isinstance(age, (int, float)) or not 0 <= age <= max_receipt_age:
        reasons.append('WEBSOCKET_RECEIPT_STALE_OR_MISSING')
    top = after.get('observed_top_book') or {}
    if top.get('instrument_key') != key:
        reasons.append('WEBSOCKET_CONTRACT_KEY_MISMATCH')
    wb, wa = _price(top.get('bid')), _price(top.get('ask'))
    result['ws_bid'], result['ws_ask'] = wb, wa
    if wb is None or wa is None or wa < wb:
        reasons.append('WEBSOCKET_BBO_INVALID')
    found = find_rest_contract(rows, key)
    if not found:
        reasons.append('REST_EXACT_CONTRACT_NOT_UNIQUELY_FOUND')
    else:
        side, contract = found
        md = contract.get('market_data') or {}
        rb, ra = _price(md.get('bid_price')), _price(md.get('ask_price'))
        result.update(rest_side=side, rest_bid=rb, rest_ask=ra)
        if rb is None or ra is None or ra < rb:
            reasons.append('REST_BBO_INVALID')
    if not reasons:
        result['observed'] = True
        result['status'] = 'COMPARABLE_OBSERVATIONS_RECORDED'
        result['bid_difference'] = round(wb - rb, 4)
        result['ask_difference'] = round(wa - ra, 4)
        result['prices_equal_within_0_01'] = abs(wb - rb) <= .01 and abs(wa - ra) <= .01
        # Equality across independently received sources is not exchange-time certification.
    else:
        result['status'] = 'OBSERVATION_BLOCKED'
    result['reasons'] += ['EXCHANGE_BID_ASK_TIMESTAMP_PROVENANCE_UNVERIFIED',
                          'LIVE_REPLAY_AND_RECONNECT_TEST_PENDING']
    return result
