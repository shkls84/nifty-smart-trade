"""Read-only Upstox adapter with bounded cache, single-flight and 429 cooldown.

Cache is process-local and best-effort; production multi-worker setups need a
shared Redis/DB rate budget. No order placement or signal activation here.
"""
import asyncio
import hashlib
import os
import time
from datetime import datetime, timezone, time as clock_time
from zoneinfo import ZoneInfo
from email.utils import parsedate_to_datetime

import httpx
from fastapi import HTTPException

BASE = 'https://api.upstox.com'
_CACHE = {}
_INFLIGHT = {}
_COOLDOWN_UNTIL = 0.0
_LOCK = asyncio.Lock()
_MAX_CACHE = 128
# A single process-wide gate paces distinct upstream calls (cache hits do not wait).
_PACING_LOCK = asyncio.Lock()
_NETWORK_LOCK = asyncio.Lock()
_NEXT_REQUEST_AT = 0.0
_STATS = {'upstream_requests': 0, 'cache_hits': 0, 'singleflight_joins': 0, 'cooldown_blocks': 0, 'cache_misses': 0, 'expired_entries': 0}


def cache_diagnostics():
    now = time.monotonic()
    return {
        'mode': 'process_local', 'multi_worker_shared': False,
        'fresh_entries': sum(expiry > now for expiry, _ in _CACHE.values()),
        'cache_entry_ttl_remaining_seconds': sorted(round(expiry - now, 2) for expiry, _ in _CACHE.values() if expiry > now),
        'cache_keys_count': len(_CACHE),
        'intraday_cache_ttl_seconds': _ttl('/v3/historical-candle/intraday/example/minutes/1'),
        'inflight_requests': len(_INFLIGHT),
        'cooldown_remaining_seconds': max(0, int(_COOLDOWN_UNTIL - now + .999)),
        'min_request_spacing_seconds': max(0.0, float(os.getenv('NST_UPSTOX_MIN_REQUEST_SPACING_SECONDS', '4'))),
        **_STATS, 'stale_data_served': False, 'research_only': True,
        'decision': 'NO_TRADE', 'signal_enabled': False,
    }


async def _pace_upstream():
    global _NEXT_REQUEST_AT
    spacing = max(0.0, float(os.getenv('NST_UPSTOX_MIN_REQUEST_SPACING_SECONDS', '4')))
    async with _PACING_LOCK:
        now = time.monotonic()
        if now < _COOLDOWN_UNTIL:
            remaining = max(1, int(_COOLDOWN_UNTIL - now + .999))
            raise HTTPException(503, {'code': 'UPSTREAM_COOLDOWN', 'upstream_http_status': 429, 'retry_after_seconds': remaining,
                                       'message': 'Upstox rate-limit cooldown active.'},
                                headers={'Retry-After': str(remaining)})
        wait = max(0.0, _NEXT_REQUEST_AT - now)
        if wait:
            await asyncio.sleep(wait)
        now = time.monotonic()
        if now < _COOLDOWN_UNTIL:
            remaining = max(1, int(_COOLDOWN_UNTIL - now + .999))
            raise HTTPException(503, {'code': 'UPSTREAM_COOLDOWN', 'upstream_http_status': 429, 'retry_after_seconds': remaining,
                                       'message': 'Upstox rate-limit cooldown active.'},
                                headers={'Retry-After': str(remaining)})
        _NEXT_REQUEST_AT = now + spacing
        _STATS['upstream_requests'] += 1



def _market_session_closed(now=None):
    """Conservative IST session awareness; unverified holidays are not inferred."""
    ist = (now or datetime.now(timezone.utc)).astimezone(ZoneInfo('Asia/Kolkata'))
    return ist.weekday() >= 5 or ist.time() >= clock_time(15, 35) or ist.time() < clock_time(9, 0)


def _ttl(path):
    if '/historical-candle/' in path:
        if '/intraday/' in path:
            if _market_session_closed():
                return max(60, min(3600, int(os.getenv('NST_CLOSED_SESSION_CACHE_SECONDS', '900'))))
            return max(10, min(60, int(os.getenv('NST_CANDLE_CACHE_SECONDS', '30'))))
        return max(60, min(3600, int(os.getenv('NST_HISTORICAL_CACHE_SECONDS', '600'))))
    if '/option/contract' in path:
        return 300
    if '/option/chain' in path:
        return 15
    return 3


def _retry_seconds(header):
    if not header:
        return 60
    try:
        return max(1, int(float(header) + .999))
    except (TypeError, ValueError, OverflowError):
        try:
            d = parsedate_to_datetime(header)
            return max(1, int((d - datetime.now(timezone.utc)).total_seconds() + .999))
        except (TypeError, ValueError, OverflowError):
            return 60


def _key(path, params, token):
    # Token fingerprint avoids serving cached data across credentials.
    return (hashlib.sha256(token.encode()).hexdigest()[:16], path, tuple(sorted((str(k), str(v)) for k,v in (params or {}).items())))


async def _request(path, params, token):
    async with _NETWORK_LOCK:
        return await _request_serial(path, params, token)


async def _request_serial(path, params, token):
    global _COOLDOWN_UNTIL
    await _pace_upstream()
    headers = {'Authorization': f'Bearer {token}', 'Accept': 'application/json'}
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(BASE + path, headers=headers, params=params)
        if response.status_code == 429:
            seconds = _retry_seconds(response.headers.get('Retry-After'))
            async with _LOCK:
                _COOLDOWN_UNTIL = max(_COOLDOWN_UNTIL, time.monotonic() + seconds)
            raise HTTPException(503, {'code': 'UPSTREAM_RATE_LIMIT', 'upstream_http_status': 429, 'retry_after_seconds': seconds,
                                      'message': 'Upstox rate limited requests; retry later. No automatic retry.'},
                                headers={'Retry-After': str(seconds)})
        if response.status_code >= 400:
            raise HTTPException(502, {'code': 'UPSTREAM_ERROR', 'upstream_http_status': response.status_code,
                                      'message': 'Upstox request failed; verify permissions and instrument.'})
        payload = response.json()
        if not isinstance(payload, dict) or payload.get('status') == 'error':
            raise HTTPException(502, 'Upstox returned an error payload')
        return payload
    except httpx.TimeoutException:
        raise HTTPException(504, 'Upstox API timed out')
    except httpx.RequestError:
        raise HTTPException(502, 'Upstox API connection failed')
    except ValueError:
        raise HTTPException(502, 'Upstox returned invalid JSON')


async def get_json(path: str, params: dict | None = None) -> dict:
    token = os.getenv('UPSTOX_ACCESS_TOKEN', '').strip()
    if not token:
        raise HTTPException(503, 'UPSTOX_ACCESS_TOKEN not configured on server')
    key = _key(path, params, token)
    now = time.monotonic()
    async with _LOCK:
        cached = _CACHE.get(key)
        if cached and cached[0] > now:
            _STATS['cache_hits'] += 1
            return cached[1]
        _STATS['cache_misses'] += 1
        if cached:
            _STATS['expired_entries'] += 1
            _CACHE.pop(key, None)
        if now < _COOLDOWN_UNTIL:
            seconds = max(1, int(_COOLDOWN_UNTIL - now) + 1)
            _STATS['cooldown_blocks'] += 1
            raise HTTPException(503, {'code':'UPSTREAM_COOLDOWN', 'upstream_http_status':429, 'retry_after_seconds': seconds,
                                      'message':'Upstox rate-limit cooldown active.'},
                                headers={'Retry-After': str(seconds)})
        task = _INFLIGHT.get(key)
        if task is not None:
            _STATS['singleflight_joins'] += 1
        if task is None:
            task = asyncio.create_task(_request(path, params, token))
            _INFLIGHT[key] = task
    try:
        payload = await asyncio.shield(task)
        async with _LOCK:
            _CACHE[key] = (time.monotonic() + _ttl(path), payload)
            if len(_CACHE) > _MAX_CACHE:
                for k in list(_CACHE)[:len(_CACHE) - _MAX_CACHE]:
                    _CACHE.pop(k, None)
        return payload
    finally:
        if task.done():
            async with _LOCK:
                if _INFLIGHT.get(key) is task:
                    _INFLIGHT.pop(key, None)
