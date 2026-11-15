"""Read-only, rate-limited NIFTY quote endpoint. Not a streaming market feed."""
import asyncio
import os
import time
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException
from upstox import get_json

router = APIRouter()
_cache = None
_cache_at = 0.0
_lock = asyncio.Lock()


def extract_ltp(payload, key):
    data = payload.get('data')
    if not isinstance(data, dict):
        raise HTTPException(502, 'Invalid Upstox quote data')
    # Upstox may key results by exchange:trading_symbol rather than instrument_key.
    candidates = [v for v in data.values() if isinstance(v, dict)]
    matched = next((v for v in candidates if v.get('instrument_token') == key or v.get('instrument_key') == key), None)
    if matched is None and len(candidates) == 1:
        matched = candidates[0]
    if matched is None:
        raise HTTPException(502, 'NIFTY quote not found in response')
    ltp = matched.get('last_price')
    if not isinstance(ltp, (int, float)) or isinstance(ltp, bool) or ltp <= 0:
        raise HTTPException(502, 'Invalid NIFTY last price')
    return float(ltp)


@router.get('/api/live-quote')
async def live_quote():
    """REST quote snapshot, max one upstream request per five seconds per worker."""
    global _cache, _cache_at
    now = time.monotonic()
    if _cache is not None and now - _cache_at < 5:
        return {**_cache, 'cache_age_seconds': round(now - _cache_at, 2)}
    async with _lock:
        now = time.monotonic()
        if _cache is not None and now - _cache_at < 5:
            return {**_cache, 'cache_age_seconds': round(now - _cache_at, 2)}
        key = os.getenv('NIFTY_INSTRUMENT_KEY', 'NSE_INDEX|Nifty 50')
        payload = await get_json('/v2/market-quote/ltp', {'instrument_key': key})
        value = extract_ltp(payload, key)
        _cache = {'instrument_key': key, 'ltp': value,
                  'received_at_utc': datetime.now(timezone.utc).isoformat(),
                  'source': 'upstox_rest_snapshot', 'streaming': False,
                  'decision': 'NO_TRADE', 'research_only': True}
        _cache_at = time.monotonic()
        return {**_cache, 'cache_age_seconds': 0}
