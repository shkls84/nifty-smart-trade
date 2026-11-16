"""Read-only Upstox adapter with bounded cache, single-flight and 429 cooldown.

Cache is process-local and best-effort; production multi-worker setups need a
shared Redis/DB rate budget. No order placement or signal activation here.
"""
import asyncio
import hashlib
import os
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import httpx
from fastapi import HTTPException

BASE = 'https://api.upstox.com'
_CACHE = {}
_INFLIGHT = {}
_COOLDOWN_UNTIL = 0.0
_LOCK = asyncio.Lock()
_MAX_CACHE = 128


def _ttl(path):
    if '/historical-candle/' in path:
        return max(15, int(os.getenv('NST_CANDLE_CACHE_SECONDS', '60')))
    if '/option/chain' in path:
        return 10
    return 3


def _retry_seconds(header):
    if not header:
        return 60
    try:
        return max(1, min(900, int(float(header))))
    except (TypeError, ValueError, OverflowError):
        try:
            d = parsedate_to_datetime(header)
            return max(1, min(900, int((d - datetime.now(timezone.utc)).total_seconds())))
        except (TypeError, ValueError, OverflowError):
            return 60


def _key(path, params, token):
    # Token fingerprint avoids serving cached data across credentials.
    return (hashlib.sha256(token.encode()).hexdigest()[:16], path, tuple(sorted((str(k), str(v)) for k,v in (params or {}).items())))


async def _request(path, params, token):
    global _COOLDOWN_UNTIL
    headers = {'Authorization': f'Bearer {token}', 'Accept': 'application/json'}
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(BASE + path, headers=headers, params=params)
        if response.status_code == 429:
            seconds = _retry_seconds(response.headers.get('Retry-After'))
            async with _LOCK:
                _COOLDOWN_UNTIL = max(_COOLDOWN_UNTIL, time.monotonic() + seconds)
            raise HTTPException(503, {'code': 'UPSTREAM_RATE_LIMIT', 'retry_after_seconds': seconds,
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
            return cached[1]
        if now < _COOLDOWN_UNTIL:
            seconds = max(1, int(_COOLDOWN_UNTIL - now) + 1)
            raise HTTPException(503, {'code':'UPSTREAM_COOLDOWN', 'retry_after_seconds': seconds,
                                      'message':'Upstox rate-limit cooldown active.'},
                                headers={'Retry-After': str(seconds)})
        task = _INFLIGHT.get(key)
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
