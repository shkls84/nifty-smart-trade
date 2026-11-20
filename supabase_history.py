"""NST-only Supabase REST storage. No trading decisions or secret disclosure."""
import hashlib
import json
import os
import httpx

TABLE = 'nst_historical_candles'

def config():
    url = os.getenv('NST_SUPABASE_URL') or os.getenv('SUPABASE_URL')
    key = os.getenv('NST_SUPABASE_SERVICE_ROLE_KEY') or os.getenv('SUPABASE_SERVICE_ROLE_KEY')
    if not url or not key or not url.startswith('https://'):
        return None
    return url.rstrip('/'), key

def digest(candles):
    raw = json.dumps(candles, sort_keys=True, separators=(',', ':'), allow_nan=False)
    return hashlib.sha256(raw.encode()).hexdigest()

async def save_and_verify(instrument, day, candles):
    settings = config()
    if settings is None:
        return {'status':'NOT_CONFIGURED','readback_verified':False}
    url, key = settings
    headers = {'apikey':key,'Authorization':f'Bearer {key}','Content-Type':'application/json',
               'Prefer':'resolution=merge-duplicates,return=minimal'}
    checksum = digest(candles)
    row = {'instrument_key':instrument,'trading_date':day,'timeframe_minutes':1,
           'candle_count':len(candles),'sha256':checksum,'candles':candles}
    try:
        async with httpx.AsyncClient(timeout=25) as client:
            resp = await client.post(f'{url}/rest/v1/{TABLE}?on_conflict=instrument_key,trading_date,timeframe_minutes',
                                     headers=headers,json=[row])
            if resp.status_code not in (200,201,204):
                return {'status':'WRITE_REJECTED','upstream_http_status':resp.status_code,'readback_verified':False}
            params={'instrument_key':f'eq.{instrument}','trading_date':f'eq.{day}',
                    'timeframe_minutes':'eq.1','select':'candle_count,sha256,candles','limit':'1'}
            check = await client.get(f'{url}/rest/v1/{TABLE}',headers=headers,params=params)
            if check.status_code != 200:
                return {'status':'READ_REJECTED','upstream_http_status':check.status_code,'readback_verified':False}
            rows=check.json()
            valid=(len(rows)==1 and rows[0].get('candle_count')==len(candles) and
                   rows[0].get('sha256')==checksum and rows[0].get('candles')==candles)
            return {'status':'READBACK_VERIFIED' if valid else 'READBACK_MISMATCH',
                    'readback_verified':valid,'candle_count':len(candles)}
    except (httpx.HTTPError,ValueError,TypeError) as exc:
        return {'status':'STORAGE_ERROR','error_type':type(exc).__name__,'readback_verified':False}

async def verify_existing(instrument, day, candles):
    """Read-only exact checksum/content verification of previously persisted broker candles."""
    settings = config()
    if settings is None:
        return {'status': 'NOT_CONFIGURED', 'readback_verified': False}
    url, key = settings
    if not isinstance(candles, list) or not candles:
        return {'status': 'INVALID_EXPECTED_CANDLES', 'readback_verified': False}
    checksum = digest(candles)
    headers = {'apikey': key, 'Authorization': f'Bearer {key}'}
    params = {'instrument_key': f'eq.{instrument}', 'trading_date': f'eq.{day}',
              'timeframe_minutes': 'eq.1', 'select': 'candle_count,sha256,candles', 'limit': '1'}
    try:
        async with httpx.AsyncClient(timeout=25) as client:
            response = await client.get(f'{url}/rest/v1/{TABLE}', headers=headers, params=params)
        if response.status_code != 200:
            return {'status': 'READ_REJECTED', 'upstream_http_status': response.status_code,
                    'readback_verified': False}
        rows = response.json()
        valid = (isinstance(rows, list) and len(rows) == 1 and
                 rows[0].get('candle_count') == len(candles) and
                 rows[0].get('sha256') == checksum and rows[0].get('candles') == candles)
        return {'status': 'READBACK_VERIFIED' if valid else 'READBACK_MISMATCH',
                'readback_verified': valid, 'candle_count': len(candles)}
    except (httpx.HTTPError, ValueError, TypeError) as exc:
        return {'status': 'STORAGE_ERROR', 'error_type': type(exc).__name__, 'readback_verified': False}


async def audit_stored_sessions(instrument, days):
    """Read-only Supabase integrity audit; never fetches broker data or writes rows.

    Checks stored candle count and SHA256 against the stored JSON. This detects
    storage corruption, but cannot independently establish broker authenticity.
    """
    settings = config()
    if settings is None:
        return {'status': 'NOT_CONFIGURED', 'all_sessions_verified': False, 'sessions': []}
    url, key = settings
    headers = {'apikey': key, 'Authorization': f'Bearer {key}'}
    results = []
    try:
        async with httpx.AsyncClient(timeout=25) as client:
            for day in days:
                params = {'instrument_key': f'eq.{instrument}', 'trading_date': f'eq.{day}',
                          'timeframe_minutes': 'eq.1', 'select': 'candle_count,sha256,candles',
                          'limit': '2'}
                response = await client.get(f'{url}/rest/v1/{TABLE}', headers=headers, params=params)
                entry = {'trading_date': str(day), 'verified': False}
                if response.status_code != 200:
                    entry.update(status='READ_REJECTED', upstream_http_status=response.status_code)
                else:
                    rows = response.json()
                    if not isinstance(rows, list) or len(rows) != 1:
                        entry['status'] = 'MISSING_OR_DUPLICATE_RECORD'
                    else:
                        row = rows[0]
                        candles = row.get('candles')
                        count = row.get('candle_count')
                        valid = (isinstance(candles, list) and len(candles) > 0
                                 and type(count) is int and count == len(candles)
                                 and isinstance(row.get('sha256'), str)
                                 and row['sha256'] == digest(candles))
                        entry.update(status='STORED_INTEGRITY_VERIFIED' if valid else 'INTEGRITY_MISMATCH',
                                     verified=valid, candle_count=len(candles) if isinstance(candles, list) else None)
                results.append(entry)
    except (httpx.HTTPError, ValueError, TypeError, OverflowError) as exc:
        return {'status': 'STORAGE_ERROR', 'error_type': type(exc).__name__,
                'all_sessions_verified': False, 'sessions': results}
    verified = bool(results) and len(results) == len(days) and all(x['verified'] for x in results)
    return {'status': 'STORED_INTEGRITY_VERIFIED' if verified else 'ACTION_REQUIRED',
            'all_sessions_verified': verified, 'sessions': results}
