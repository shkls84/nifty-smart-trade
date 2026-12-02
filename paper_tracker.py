"""Research-only, manually supplied paper trade journal. No broker order methods."""
import os
import re
import sqlite3
import threading
from datetime import datetime, timezone
from contextlib import closing
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

router = APIRouter(prefix='/api/paper', tags=['paper-research'])
_LOCK = threading.RLock()


def _db_path():
    return os.getenv('NST_PAPER_DB_PATH', str(Path(__file__).with_name('nst_paper.sqlite3')))


def _postgres_configured():
    return bool(os.getenv('NST_PAPER_DATABASE_URL'))


def _storage_evidence():
    if _postgres_configured():
        return {'dedicated_disk_mount_observed': False, 'restart_persistence_verified': False,
                'storage_mount_type': None, 'postgres_configured': True}

    # A configured path alone does not establish persistence. Check the actual mount.
    configured = bool(os.getenv('NST_PAPER_DB_PATH'))
    path = Path(_db_path()).resolve()
    mount = None
    try:
        for line in Path('/proc/self/mountinfo').read_text().splitlines():
            fields = line.split(' - ', 1)
            left, right = fields[0].split(), fields[1].split()
            target = Path(re.sub(r'\\([0-7]{3})', lambda m: chr(int(m.group(1), 8)), left[4]))
            if target == path or target in path.parents:
                if mount is None or len(target.parts) > len(mount[0].parts):
                    mount = (target, right[0])
    except (OSError, ValueError, IndexError):
        pass
    dedicated = bool(configured and mount and mount[0] != Path('/') and mount[1] not in {'tmpfs','ramfs','overlay'})
    return {'dedicated_disk_mount_observed': dedicated,
            'restart_persistence_verified': False,
            'storage_mount_type': mount[1] if mount else None}


def _connect():
    if _postgres_configured():
        from postgres_storage import connect
        return connect(os.environ['NST_PAPER_DATABASE_URL'])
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
    model_config = ConfigDict(allow_inf_nan=False)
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
        if expiry_date < max(self.quote_time.astimezone(IST).date(), datetime.now(IST).date()):
            raise ValueError('expiry must not predate quote date')
        risk = (self.entry_price - self.stop_loss) / self.entry_price
        if not 0.05 - 1e-12 <= risk <= 0.08 + 1e-12:
            raise ValueError('paper stop loss must be 5–8% below entry')
        if not self.entry_price < self.target1 < self.target2 < self.target3:
            raise ValueError('targets must increase above entry price')
        return self


class PaperMark(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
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
    with _LOCK, closing(_connect()) as con, con:
        rows = con.execute('SELECT status, COUNT(*) n FROM paper_trades GROUP BY status').fetchall()
        from storage_probe import _read_status
        probe = _read_status(con)
    evidence = _storage_evidence()
    evidence['restart_persistence_verified'] = probe['restart_persistence_verified']
    evidence['probe_armed'] = probe['probe_armed']
    evidence['postgres_restart_readback_verified'] = probe['postgres_restart_readback_verified']
    evidence['backup_restore_verified'] = probe['backup_restore_verified']
    return {'mode': 'manual_paper_journal', 'research_only': True,
            'automatic_trading': False, 'signal_enabled': False,
            'quote_validation': 'USER_SUPPLIED_NOT_INDEPENDENTLY_VERIFIED',
            'storage': 'supabase_postgresql' if _postgres_configured() else 'sqlite_configured_path' if os.getenv('NST_PAPER_DB_PATH') else 'sqlite_local_ephemeral_unless_persistent_disk_configured',
            'durable_storage_verified': probe['storage_durable'],
            **evidence,
            'database_path_configured': bool(os.getenv('NST_PAPER_DB_PATH')) or _postgres_configured(),
            'counts': {r['status']: r['n'] for r in rows}}


@router.post('/trades', status_code=201)
def create_paper_trade(payload: PaperEntry):
    identifier = str(uuid4())
    from r1_daily_limit import observe_daily_limit
    from contextlib import closing
    with _LOCK, closing(_connect()) as con, con:
        con.execute('BEGIN IMMEDIATE')
        clock = datetime.now(timezone.utc)
        limit = observe_daily_limit(clock, con.execute('SELECT created_at FROM paper_trades'))
        if limit['status'] != 'PAPER_LIMIT_UNUSED':
            raise HTTPException(409 if limit['status'] == 'PAPER_LIMIT_REACHED' else 503, limit['status'])
        now = clock.isoformat()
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
    with _LOCK, closing(_connect()) as con, con:
        rows = con.execute('SELECT * FROM paper_trades ORDER BY created_at DESC LIMIT 200').fetchall()
    return {'trades': [dict(r) for r in rows], 'research_only': True,
            'quote_verified': False, 'automatic_trading': False}


@router.post('/trades/{trade_id}/marks')
def add_paper_mark(trade_id: str, payload: PaperMark):
    with _LOCK, closing(_connect()) as con, con:
        con.execute('BEGIN IMMEDIATE')
        trade = con.execute('SELECT * FROM paper_trades WHERE id=?', (trade_id,)).fetchone()
        if not trade:
            raise HTTPException(404, 'Paper trade not found')
        if trade['status'] != 'OPEN':
            raise HTTPException(409, 'Paper trade already closed')
        if payload.observed_at.astimezone(IST).date() > datetime.fromisoformat(trade['expiry']).date():
            raise HTTPException(422, 'Observation cannot postdate contract expiry')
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
    with _LOCK, closing(_connect()) as con, con:
        con.execute('BEGIN IMMEDIATE')
        trade = con.execute('SELECT * FROM paper_trades WHERE id=?', (trade_id,)).fetchone()
        if not trade:
            raise HTTPException(404, 'Paper trade not found')
        if trade['status'] != 'OPEN':
            raise HTTPException(409, 'Already closed')
        if payload.observed_at.astimezone(IST).date() > datetime.fromisoformat(trade['expiry']).date():
            raise HTTPException(422, 'Observation cannot postdate contract expiry')
        if payload.observed_at.astimezone(timezone.utc) < datetime.fromisoformat(trade['quote_time']).astimezone(timezone.utc):
            raise HTTPException(422, 'Close cannot predate entry')
        previous = con.execute('SELECT observed_at FROM paper_marks WHERE trade_id=? ORDER BY id DESC LIMIT 1', (trade_id,)).fetchone()
        if previous and payload.observed_at < datetime.fromisoformat(previous['observed_at']):
            raise HTTPException(422, 'Close cannot predate latest mark')
        con.execute("UPDATE paper_trades SET status='CLOSED',exit_price=?,closed_at=? WHERE id=?",
                    (payload.premium, payload.observed_at.isoformat(), trade_id))
        pnl = (payload.premium - trade['entry_price']) * trade['quantity']
        return {'id': trade_id, 'status': 'CLOSED', 'paper_pnl': round(pnl, 2),
                'fees_included': False, 'slippage_included': False,
                'quote_verified': False, 'research_only': True}


@router.get('/performance')
def paper_performance():
    with _LOCK, closing(_connect()) as con, con:
        rows = con.execute("SELECT entry_price,exit_price,quantity FROM paper_trades WHERE status='CLOSED'").fetchall()
    pnls = [(r['exit_price']-r['entry_price'])*r['quantity'] for r in rows]
    return {'closed_trades': len(pnls), 'wins': sum(x>0 for x in pnls),
            'losses': sum(x<0 for x in pnls), 'paper_pnl_before_costs': round(sum(pnls),2),
            'win_rate': round(sum(x>0 for x in pnls)/len(pnls),4) if pnls else None,
            'fees_included': False, 'slippage_included': False,
            'quote_verified': False, 'research_only': True}


@router.get('/trades/{trade_id}/timeline')
def paper_timeline(trade_id: str):
    with _LOCK, closing(_connect()) as con, con:
        con.execute('BEGIN')
        trade = con.execute('SELECT * FROM paper_trades WHERE id=?', (trade_id,)).fetchone()
        if not trade:
            raise HTTPException(404, 'Paper trade not found')
        marks = con.execute('SELECT observed_at,premium,source FROM paper_marks WHERE trade_id=? ORDER BY id', (trade_id,)).fetchall()
    return {'trade': dict(trade), 'marks': [dict(m) for m in marks],
            'research_only': True, 'quote_verified': False, 'automatic_trading': False}


@router.get('/performance/cost-scenario')
def paper_cost_scenario(cost_per_trade: float = 100.0):
    import math
    if not math.isfinite(cost_per_trade) or not 0 <= cost_per_trade <= 100000:
        raise HTTPException(422, 'Invalid cost scenario')
    with _LOCK, closing(_connect()) as con, con:
        rows = con.execute("SELECT entry_price,exit_price,quantity FROM paper_trades WHERE status='CLOSED'").fetchall()
    gross = sum((r['exit_price']-r['entry_price'])*r['quantity'] for r in rows)
    return dict(closed_trades=len(rows), gross_pnl=round(gross,2), assumed_cost_per_trade=cost_per_trade, net_scenario_pnl=round(gross-len(rows)*cost_per_trade,2), actual_costs_verified=False, research_only=True, automatic_trading=False)
