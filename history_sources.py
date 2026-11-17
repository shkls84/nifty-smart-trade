"""Bounded historical source fallback, no inferred holidays or synthetic bars."""
from urllib.parse import quote
from upstox import get_json
from fastapi import HTTPException


def safe_error(exc):
    """Only allowlisted upstream diagnostics; never expose token, URL or body."""
    result = {"error_type": type(exc).__name__}
    if isinstance(exc, HTTPException):
        result["http_status"] = exc.status_code
        detail = exc.detail
        if isinstance(detail, dict):
            for key in ("code", "upstream_http_status", "retry_after_seconds"):
                value = detail.get(key)
                if key == "code" and isinstance(value, str) and value in ("UPSTREAM_ERROR", "UPSTREAM_RATE_LIMIT", "UPSTREAM_COOLDOWN"):
                    result[key] = value
                elif key != "code" and isinstance(value, int):
                    result[key] = value
    return result



def legacy_path(key, interval, day):
    # Upstox historical candle v2 uses /{instrument}/{interval}/{to_date}/{from_date}.
    return f'/v2/historical-candle/{quote(key, safe="")}/{interval}minute/{day}/{day}'


async def fetch_with_legacy(key, interval, day, parse, primary):
    """Only attempt V2 if V3 returned zero candles. Never merge feeds."""
    if primary['candles']:
        return {**primary, 'source': 'upstox_v3_historical', 'fallback_attempted': False}
    if interval != 1:
        return {**primary, 'source': 'upstox_v3_historical', 'fallback_attempted': False,
                'fallback_status': 'NOT_SUPPORTED_FOR_INTERVAL',
                'fallback_reason': 'UPSTOX_V2_SUPPORTS_ONLY_1MINUTE_30MINUTE_AND_HIGHER_PERIODS'}
    try:
        payload = await get_json(legacy_path(key, interval, day))
        rows = parse(payload)
        if rows:
            return {**primary, 'candles': rows, 'source': 'upstox_v2_historical',
                    'fallback_attempted': True, 'fallback_status': 'DATA_RETURNED'}
        return {**primary, 'source': 'upstox_v3_historical',
                'fallback_attempted': True, 'fallback_status': 'EMPTY'}
    except Exception as exc:
        # Do not expose upstream credentials or raw exception contents.
        return {**primary, 'source': 'upstox_v3_historical',
                'fallback_attempted': True, 'fallback_status': 'UNAVAILABLE',
                'fallback_error_type': type(exc).__name__,
                'fallback_error': safe_error(exc)}
