"""Research-only, manually supplied paper trade journal. No broker order methods."""
import os
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, model_validator

router = APIRouter(prefix='/api/paper', tags=['paper-research'])
_LOCK = threading.RLock()


def _db_path():
    return os.getenv('NST_PAPER_DB_PATH', str(Path(__file__).with_name('nst_paper.sqlite3')))


def _connect():
    db = Path(_db_path())
    db.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(db), timeout=10)
    con.row_factory = sqlite3.Row
    con.execute('''CREATE TABLE IF NOT EXISTS paper_trades (
        id TEXT PRIMARY KEY, created_at TEXT NOT NULL, instrument_key TEXT NOT NULL,
        option_type TEXT NOT NULL, strike REAL NOT NULL, expiry TEXT NOT NULL,
        entry_price REAL NOT NULL, stop_loss REAL NOT NULL, target1 REAL NOT NULL,
        target2 REAL NOT NULL, target3 REAL NOT NULL, quantity INTEGER NOT NULL,
        quote_time TEXT NOT NULL, quote_source TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'OPEN', exit_price REAL, closed_at TEXT,
        note TEXT NOT NULL DEFAULT '')''')
    con.execute('''CREATE TABLE IF NOT EXISTS paper_marks (
        id INTEGER PRIMARY KEY AUTOINCREMENT, trade_id TEXT NOT NULL,
        observed_at TEXT NOT NULL, premium REAL NOT NULL, source TEXT NOT NULL,
        FOREIGN KEY(trade_id) REFERENCES paper_trades(id))''')
    con.commit()
    return con


class PaperEntry(BaseModel):
    option_type: Literal['CE', 'PE']
    strike: float = Field(gt=0)
    expiry: str
    entry_price: float = Field(gt=0)
    stop_loss: float = Field(gt=0)
    target1: float = Field(gt=0)
    target2: float = Field(gt=0)
    target3: float = Field(gt=0)
    quantity: int = Field(gt=0, le=100000)
    quote_time: datetime
    quote_source: str = Field(min_length=3, max_length=120)
    note: str = Field(default='', max_length=500)

    @model_validator(mode='after')
    def validate_paper_entry(self):
        from datetime import date
        try:
            expiry_date = date.fromisoformat(self.expiry)
        except ValueError as exc:
            raise ValueError('expiry must be YYYY-MM-DD') from exc
        if self.quote_time.tzinfo is None:
            raise ValueError('quote_time must include timezone')
        if self.quote_time.astimezone(timezone.utc) > datetime.now(timezone.utc):
            raise ValueError('quote_time cannot be in the future')
        if expiry_date < self.quote_time.date():
            raise ValueError('expiry must not predate quote date')
        risk = (self.entry_price - self.stop_loss) / self.entry_price
        if not 0.05 <= risk <= 0.08:
            raise ValueError('paper stop loss must be 5–8% below entry')
        if not self.entry_price < self.target1 < self.target2 < self.target3:
            raise ValueError('targets must increase above entry price')
        return self


class PaperMark(BaseModel):
    premium: float = Field(gt=0)
    observed_at: datetime
    source: str = Field(min_length=3, max_length=120)

    @model_validator(mode='after')
    def check_timestamp(self):
        if self.observed_at.tzinfo is None or self.observed_at.astimezone(timezone.utc) > datetime.now(timezone.utc):
            raise ValueError('observed_at must be timezone-aware and not future')
        return self


@router.get('/status')
def paper_status():
    with _LOCK, _connect() as con:
        rows = con.execute('SELECT status, COUNT(*) n FROM paper_trades GROUP BY status').fetchall()
    return {'mode': 'manual_paper_journal', 'research_only': True,
            'automatic_trading': False, 'signal_enabled': False,
            'quote_validation': 'USER_SUPPLIED_NOT_INDEPENDENTLY_VERIFIED',
            'storage': 'sqlite_configured_path' if os.getenv('NST_PAPER_DB_PATH') else 'sqlite_local_ephemeral_unless_persistent_disk_configured',
            'durable_storage_verified': False,
            'database_path_configured': bool(os.getenv('NST_PAPER_DB_PATH')),
            'counts': {r['status']: r['n'] for r in rows}}


@router.post('/trades', status_code=201)
def create_paper_trade(payload: PaperEntry):
    identifier = str(uuid4())
    now = datetime.now(timezone.utc).isoformat()
    with _LOCK, _connect() as con:
        con.execute('''INSERT INTO paper_trades
          (id, created_at, instrument_key, option_type, strike, expiry, entry_price,
           stop_loss, target1, target2, target3, quantity, quote_time, quote_source, note)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
           (identifier, now, 'NSE_INDEX|Nifty 50', payload.option_type, payload.strike,
            payload.expiry, payload.entry_price, payload.stop_loss, payload.target1,
            payload.target2, payload.target3, payload.quantity,
            payload.quote_time.isoformat(), payload.quote_source, payload.note))
    return {'id': identifier, 'status': 'OPEN', 'research_only': True,
            'execution': 'NONE', 'quote_verified': False}


@router.get('/trades')
def list_paper_trades():
    with _LOCK, _connect() as con:
        rows = con.execute('SELECT * FROM paper_trades ORDER BY created_at DESC LIMIT 200').fetchall()
    return {'trades': [dict(r) for r in rows], 'research_only': True,
            'quote_verified': False, 'automatic_trading': False}


@router.post('/trades/{trade_id}/marks')
def add_paper_mark(trade_id: str, payload: PaperMark):
    with _LOCK, _connect() as con:
        trade = con.execute('SELECT * FROM paper_trades WHERE id=?', (trade_id,)).fetchone()
        if not trade:
            raise HTTPException(404, 'Paper trade not found')
        if trade['status'] != 'OPEN':
            raise HTTPException(409, 'Paper trade already closed')
        if payload.observed_at.astimezone(timezone.utc) < datetime.fromisoformat(trade['quote_time']).astimezone(timezone.utc):
            raise HTTPException(422, 'Mark cannot predate entry quote')
        previous = con.execute('SELECT observed_at FROM paper_marks WHERE trade_id=? ORDER BY id DESC LIMIT 1', (trade_id,)).fetchone()
        if previous and payload.observed_at.astimezone(timezone.utc) < datetime.fromisoformat(previous['observed_at']).astimezone(timezone.utc):
            raise HTTPException(422, 'Marks must be chronological')
        con.execute('INSERT INTO paper_marks (trade_id,observed_at,premium,source) VALUES (?,?,?,?)',
                    (trade_id, payload.observed_at.isoformat(), payload.premium, payload.source))
        # Marking is observational; do not assume intra-bar order or auto-fill SL/targets.
        return {'id': trade_id, 'observed_premium': payload.premium,
                'unrealized_pnl': round((payload.premium - trade['entry_price']) * trade['quantity'], 2),
                'sl_observed': payload.premium <= trade['stop_loss'],
                'targets_observed': [payload.premium >= trade[f'target{i}'] for i in (1,2,3)],
                'auto_exit': False, 'quote_verified': False, 'research_only': True}


@router.post('/trades/{trade_id}/close')
def close_paper_trade(trade_id: str, payload: PaperMark):
    with _LOCK, _connect() as con:
        trade = con.execute('SELECT * FROM paper_trades WHERE id=?', (trade_id,)).fetchone()
        if not trade:
            raise HTTPException(404, 'Paper trade not found')
        if trade['status'] != 'OPEN':
            raise HTTPException(409, 'Already closed')
        if payload.observed_at.astimezone(timezone.utc) < datetime.fromisoformat(trade['quote_time']).astimezone(timezone.utc):
            raise HTTPException(422, 'Close cannot predate entry')
        con.execute("UPDATE paper_trades SET status='CLOSED',exit_price=?,closed_at=? WHERE id=?",
                    (payload.premium, payload.observed_at.isoformat(), trade_id))
        pnl = (payload.premium - trade['entry_price']) * trade['quantity']
        return {'id': trade_id, 'status': 'CLOSED', 'paper_pnl': round(pnl, 2),
                'fees_included': False, 'slippage_included': False,
                'quote_verified': False, 'research_only': True}


@router.get('/performance')
def paper_performance():
    with _LOCK, _connect() as con:
        rows = con.execute("SELECT entry_price,exit_price,quantity FROM paper_trades WHERE status='CLOSED'").fetchall()
    pnls = [(r['exit_price']-r['entry_price'])*r['quantity'] for r in rows]
    return {'closed_trades': len(pnls), 'wins': sum(x>0 for x in pnls),
            'losses': sum(x<0 for x in pnls), 'paper_pnl_before_costs': round(sum(pnls),2),
            'win_rate': round(sum(x>0 for x in pnls)/len(pnls),4) if pnls else None,
            'fees_included': False, 'slippage_included': False,
            'quote_verified': False, 'research_only': True}
