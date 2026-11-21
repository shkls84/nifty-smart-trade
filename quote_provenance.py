"""Read-only quote provenance audit. Never certifies REST option-chain quotes.

Broker last_trade_time is not the timestamp of the displayed best bid/ask.
HTTP receipt time also cannot establish exchange-side quote freshness.
"""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo


def audit(market_data, observed_at):
    if not isinstance(observed_at, datetime) or observed_at.tzinfo is None:
        raise ValueError('observed_at must be timezone-aware')
    md = market_data if isinstance(market_data, dict) else {}
    ist = observed_at.astimezone(ZoneInfo('Asia/Kolkata'))
    minutes = ist.hour * 60 + ist.minute
    in_session = ist.weekday() < 5 and 555 <= minutes < 930
    # These flags describe the available evidence, not broker connectivity.
    return {
        'source': 'upstox_rest_option_chain',
        'exchange_bid_ask_timestamp_verified': False,
        'broker_receipt_is_exchange_timestamp': False,
        'last_trade_time_is_bid_ask_timestamp': False,
        'market_session_open_at_observation': in_session,
        'observed_at_utc': observed_at.astimezone(timezone.utc).isoformat(),
        'evidence_gaps': [
            'REST_OPTION_CHAIN_BID_ASK_TIMESTAMP_PROVENANCE_UNVERIFIED',
            'WEBSOCKET_V3_OPTION_DEPTH_TIMESTAMP_NOT_CORRELATED',
            'LIVE_REPLAY_AND_RECONNECT_TEST_PENDING',
        ],
        'observed_fields': sorted(k for k in (
            'bid_price', 'ask_price', 'last_trade_time', 'quote_timestamp',
            'volume', 'oi') if k in md),
        'safe_to_trade': False,
    }
