"""Conservative identity/provenance checks for read-only option diagnostics.

A broker receipt timestamp, trade timestamp, or instrument metadata is not
proof of the exchange timestamp of the top-of-book bid/ask.
"""


def assess_quote_identity(quote, subscription, *, expiry=None, side=None, strike=None):
    quote = quote if isinstance(quote, dict) else {}
    subscription = subscription if isinstance(subscription, dict) else {}
    selected_key = subscription.get('instrument_key')
    quote_key = quote.get('instrument_key')
    key_matches = (isinstance(selected_key, str) and bool(selected_key.strip())
                   and isinstance(quote_key, str) and quote_key == selected_key)
    metadata_matches = (
        expiry is not None and side in ('CE', 'PE') and strike is not None
        and str(quote.get('expiry', '')) == str(expiry)
        and quote.get('option_type') == side
        and _same_strike(quote.get('strike'), strike)
    )
    # Require affirmative, independent exchange BBO timestamp evidence.
    timestamp_verified = quote.get('exchange_bid_ask_timestamp_verified') is True
    # The current REST chain does not supply such evidence; no inference.
    websocket_correlated = (subscription.get('depth_decoded') is True
                            and subscription.get('exchange_bid_ask_timestamp_verified') is True
                            and subscription.get('quote_verified') is True)
    reasons = []
    if not key_matches:
        reasons.append('OPTION_QUOTE_CONTRACT_KEY_UNVERIFIED')
    if not metadata_matches:
        reasons.append('OPTION_QUOTE_METADATA_UNVERIFIED')
    if not timestamp_verified:
        reasons.append('EXCHANGE_QUOTE_TIMESTAMP_UNVERIFIED')
    if not websocket_correlated:
        reasons.append('WEBSOCKET_BBO_CORRELATION_UNVERIFIED')
    return {
        'selected_instrument_key': selected_key,
        'quote_instrument_key': quote_key,
        'contract_key_matches': key_matches,
        'contract_metadata_matches': metadata_matches,
        'exchange_bbo_timestamp_verified': timestamp_verified,
        'websocket_bbo_correlated': websocket_correlated,
        'quote_identity_verified': not reasons,
        'reasons': reasons,
        'research_only': True,
    }


def _same_strike(a, b):
    try:
        return float(a) == float(b)
    except (ValueError, TypeError, OverflowError):
        return False
