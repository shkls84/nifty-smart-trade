"""Read-only broker quote observations, explicitly unverified without exchange timestamps."""
import os
import hashlib
import json
import sqlite3
from datetime import date, datetime, timezone
from typing import Literal
from fastapi import APIRouter, HTTPException, Query
from paper_quotes import validate_chain_quote
from paper_tracker import _connect, _LOCK
from upstox import get_json

router = APIRouter(prefix='/api/paper', tags=['paper-research'])


def _ensure_table(con):
    con.execute('''CREATE TABLE IF NOT EXISTS quote_observations (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      received_at TEXT NOT NULL,
      option_type TEXT NOT NULL,
      strike REAL NOT NULL,
      expiry TEXT NOT NULL,
      bid REAL, ask REAL, spread_pct REAL,
      volume REAL, open_interest REAL,
      exchange_timestamp TEXT,
      quote_verified INTEGER NOT NULL DEFAULT 0,
      reasons TEXT NOT NULL,
      observation_fingerprint TEXT
    )''')
    columns = {row[1] for row in con.execute("PRAGMA table_info(quote_observations)")}
    if "observation_fingerprint" not in columns:
        con.execute("ALTER TABLE quote_observations ADD COLUMN observation_fingerprint TEXT")
    con.execute("CREATE INDEX IF NOT EXISTS idx_quote_observation_fingerprint ON quote_observations(observation_fingerprint)")
    con.commit()


@router.post('/observe-quote')
async def observe_quote(option_type: Literal['CE','PE'], strike: float = Query(gt=0), expiry: date = Query(...)):
    """Fetch and persist a diagnostic snapshot; NEVER open or close a paper trade."""
    key = os.getenv('NIFTY_INSTRUMENT_KEY', 'NSE_INDEX|Nifty 50')
    response = await get_json('/v2/option/chain', {'instrument_key': key, 'expiry_date': expiry.isoformat()})
    if not isinstance(response, dict) or not isinstance(response.get('data'), list):
        raise HTTPException(502, 'Invalid option chain response')
    now = datetime.now(timezone.utc)
    result = validate_chain_quote(response['data'], option_type, strike, expiry, observed_at=now)
    # Idempotency within the same minute for identical broker payloads.
    # A new minute can represent a new observation even if price is unchanged.
    fingerprint_payload = {k: result.get(k) for k in (
        'option_type', 'strike', 'expiry', 'bid', 'ask', 'volume',
        'open_interest', 'exchange_timestamp', 'reasons')}
    fingerprint_payload['minute_bucket'] = now.strftime('%Y-%m-%dT%H:%M')
    fingerprint = hashlib.sha256(json.dumps(fingerprint_payload, sort_keys=True).encode()).hexdigest()
    with _LOCK, _connect() as con:
        _ensure_table(con)
        existing = con.execute('SELECT id FROM quote_observations WHERE observation_fingerprint=? LIMIT 1', (fingerprint,)).fetchone()
        if existing:
            return {'observation_id': existing['id'], 'duplicate_observation': True, **result,
                    'paper_trade_created': False, 'automatic_paper_entry': False, 'execution': 'NONE'}
        cursor = con.execute('''INSERT INTO quote_observations
            (received_at, option_type, strike, expiry, bid, ask, spread_pct, volume,
             open_interest, exchange_timestamp, quote_verified, reasons, observation_fingerprint)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)''',
            (now.isoformat(), option_type, strike, expiry.isoformat(), result.get('bid'),
             result.get('ask'), result.get('spread_pct'), result.get('volume'),
             result.get('open_interest'), result.get('exchange_timestamp'), 0, ','.join(result['reasons']), fingerprint))
        observation_id = cursor.lastrowid
    return {'observation_id': observation_id, 'duplicate_observation': False, **result,
            'paper_trade_created': False, 'automatic_paper_entry': False,
            'execution': 'NONE'}


@router.get('/quote-observations')
def quote_observations(limit: int = Query(50, ge=1, le=200)):
    with _LOCK, _connect() as con:
        _ensure_table(con)
        rows = con.execute('SELECT * FROM quote_observations ORDER BY id DESC LIMIT ?', (limit,)).fetchall()
    return {'observations': [dict(row) for row in rows], 'quote_verified': False,
            'research_only': True, 'automatic_trading': False}


@router.get('/quote-provenance-status')
def quote_provenance_status():
    """Conservative broker provenance disclosure; not an execution readiness signal."""
    with _LOCK, _connect() as con:
        _ensure_table(con)
        total = con.execute('SELECT COUNT(*) FROM quote_observations').fetchone()[0]
        timestamped = con.execute('SELECT COUNT(*) FROM quote_observations WHERE exchange_timestamp IS NOT NULL').fetchone()[0]
    return {'version': '0.3.10.7', 'source': 'Upstox REST option chain',
            'quote_timestamp_provenance': 'NOT_INDEPENDENTLY_VERIFIED',
            'last_trade_time_is_quote_time': False,
            'observations_total': total, 'observations_with_timestamp': timestamped,
            'storage_durable': False,
            'storage_durability_note': 'Persistent disk must be independently confirmed on hosting',
            'research_only': True, 'decision': 'NO_TRADE', 'automatic_paper_entry': False,
            'automatic_trading': False}
