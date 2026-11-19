"""Read-only NST Supabase diagnostics; never expose secrets or authorize trading."""
import httpx
from fastapi import APIRouter
from supabase_history import config, TABLE

router = APIRouter(prefix='/api/supabase', tags=['storage-diagnostics'])

@router.get('/status')
async def supabase_status():
    base = {'research_only': True, 'decision': 'NO_TRADE',
            'automatic_trading': False, 'storage_durable': False,
            'restart_durability_verified': False,
            'configured': False, 'connection_verified': False,
            'history_table_accessible': False}
    settings = config()
    if settings is None:
        return {**base, 'status': 'NOT_CONFIGURED',
                'next_step': 'Configure NST_SUPABASE_URL and NST_SUPABASE_SERVICE_ROLE_KEY on Render; never share their values.'}
    url, key = settings
    base['configured'] = True
    headers = {'apikey': key, 'Authorization': f'Bearer {key}'}
    try:
        async with httpx.AsyncClient(timeout=12, follow_redirects=False) as client:
            response = await client.get(f'{url}/rest/v1/{TABLE}',
                                        headers=headers, params={'select': 'instrument_key', 'limit': '0'})
        if response.status_code == 200:
            return {**base, 'status': 'TABLE_ACCESS_VERIFIED',
                    'connection_verified': True, 'history_table_accessible': True,
                    'next_step': 'Run controlled historical sync and verify readback across a separate service boot.'}
        if response.status_code in (401, 403):
            status = 'AUTH_REJECTED'
        elif response.status_code in (404, 406):
            status = 'TABLE_UNAVAILABLE'
        else:
            status = 'UPSTREAM_REJECTED'
        return {**base, 'status': status, 'upstream_http_status': response.status_code}
    except httpx.HTTPError as exc:
        return {**base, 'status': 'CONNECTION_ERROR', 'error_type': type(exc).__name__}
