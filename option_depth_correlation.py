"""Fail-closed correlation of Upstox V3 option depth evidence and REST chain.

This module never equates last-trade time or local receipt time with an
exchange bid/ask timestamp. No trade authorization is emitted.
"""
from datetime import datetime, timezone, timedelta
from math import isfinite


def _num(x):
    if isinstance(x, bool): return None
    try:
        v = float(x)
        return v if isfinite(v) else None
    except (ValueError, TypeError): return None


def correlate(rest_quote, ws_depth, *, expected_instrument_key, now=None, max_age_seconds=10):
    """Compare a single exact option contract's REST and WS top-of-book.

    ws_depth is a normalized observation from a separately validated decoder;
    receipt timestamp is diagnostic only, never exchange-time certification.
    """
    now = now or datetime.now(timezone.utc)
    if not isinstance(now, datetime) or now.tzinfo is None:
        raise ValueError('now must be timezone-aware')
    reasons = []
    if not isinstance(expected_instrument_key, str) or not expected_instrument_key.strip():
        reasons.append('OPTION_INSTRUMENT_KEY_MISSING')
    if not isinstance(ws_depth, dict):
        ws_depth = {}
        reasons.append('WEBSOCKET_OPTION_DEPTH_MISSING')
    if ws_depth.get('instrument_key') != expected_instrument_key:
        reasons.append('OPTION_CONTRACT_KEY_MISMATCH')
    if ws_depth.get('subscription_mode') not in ('full', 'full_d30'):
        reasons.append('OPTION_DEPTH_SUBSCRIPTION_NOT_VERIFIED')
    if ws_depth.get('connection_generation') is None:
        reasons.append('CONNECTION_GENERATION_UNVERIFIED')
    if ws_depth.get('reconnected') is True:
        reasons.append('RECONNECT_REVALIDATION_REQUIRED')
    if ws_depth.get('snapshot_complete') is not True:
        reasons.append('OPTION_DEPTH_SNAPSHOT_INCOMPLETE')
    bid = _num(ws_depth.get('bid'))
    ask = _num(ws_depth.get('ask'))
    if bid is None or ask is None or bid <= 0 or ask < bid:
        reasons.append('WEBSOCKET_BID_ASK_INVALID')
    rest_bid = _num(rest_quote.get('bid_price')) if isinstance(rest_quote, dict) else None
    rest_ask = _num(rest_quote.get('ask_price')) if isinstance(rest_quote, dict) else None
    if rest_bid is None or rest_ask is None or rest_bid <= 0 or rest_ask < rest_bid:
        reasons.append('REST_BID_ASK_INVALID')
    elif bid is not None and ask is not None and (abs(bid-rest_bid)>0.01 or abs(ask-rest_ask)>0.01):
        reasons.append('REST_WEBSOCKET_DEPTH_MISMATCH')
    received = ws_depth.get('received_at')
    if not isinstance(received, datetime) or received.tzinfo is None:
        reasons.append('WEBSOCKET_RECEIPT_TIME_MISSING')
    else:
        age = (now-received).total_seconds()
        if age < -2 or age > max_age_seconds:
            reasons.append('WEBSOCKET_DEPTH_STALE_OR_FUTURE')
    # An exchange-side timestamp specifically attached to the BBO update is
    # not established by the currently implemented V3 LTPC index stream.
    reasons.append('EXCHANGE_BID_ASK_TIMESTAMP_PROVENANCE_UNVERIFIED')
    reasons.append('LIVE_REPLAY_AND_RECONNECT_TEST_PENDING')
    return {'research_only': True, 'decision': 'NO_TRADE', 'quote_verified': False,
            'correlation_observed': not any(x in reasons for x in (
                'OPTION_CONTRACT_KEY_MISMATCH', 'REST_WEBSOCKET_DEPTH_MISMATCH',
                'WEBSOCKET_BID_ASK_INVALID', 'REST_BID_ASK_INVALID',
                'WEBSOCKET_OPTION_DEPTH_MISSING')),
            'reasons': list(dict.fromkeys(reasons)),
            'instrument_key': expected_instrument_key,
            'rest_bid': rest_bid, 'rest_ask': rest_ask,
            'ws_bid': bid, 'ws_ask': ask,
            'safe_to_trade': False}
