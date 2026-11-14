"""Read-only Upstox REST adapter. Token is never returned to clients."""
import os
import httpx
from fastapi import HTTPException

BASE = 'https://api.upstox.com'

async def get_json(path: str, params: dict | None = None) -> dict:
    token = os.getenv('UPSTOX_ACCESS_TOKEN', '').strip()
    if not token:
        raise HTTPException(503, 'UPSTOX_ACCESS_TOKEN not configured on server')
    headers = {'Authorization': f'Bearer {token}', 'Accept': 'application/json'}
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(BASE + path, headers=headers, params=params)
        if response.status_code >= 400:
            raise HTTPException(502, f'Upstox API returned HTTP {response.status_code}; check token, permissions and instrument')
        payload = response.json()
        if not isinstance(payload, dict) or payload.get('status') == 'error':
            raise HTTPException(502, 'Upstox returned an error payload')
        return payload
    except httpx.TimeoutException:
        raise HTTPException(504, 'Upstox API timed out')
    except httpx.RequestError:
        raise HTTPException(502, 'Upstox API connection failed')
