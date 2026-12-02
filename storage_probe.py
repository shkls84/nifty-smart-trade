"""Conservative database restart-persistence diagnostic; never enables trading."""
import os
from contextlib import closing
from pathlib import Path
from uuid import uuid4
from datetime import datetime, timezone
from fastapi import APIRouter
from paper_tracker import _LOCK, _connect, _db_path, _postgres_configured

router = APIRouter(prefix='/api/paper', tags=['paper-research'])
_BOOT_ID = str(uuid4())


def _ensure_probe(con):
    con.execute('''CREATE TABLE IF NOT EXISTS storage_restart_probe (
        id INTEGER PRIMARY KEY CHECK (id=1), boot_id TEXT NOT NULL,
        armed_at TEXT NOT NULL)''')
    con.commit()


def _read_status(con):
    _ensure_probe(con)
    row = con.execute('SELECT boot_id, armed_at FROM storage_restart_probe WHERE id=1').fetchone()
    configured = bool(os.getenv('NST_PAPER_DB_PATH')) or _postgres_configured()
    survives_restart = bool(row and row['boot_id'] != _BOOT_ID)
    recovery = None
    if _postgres_configured():
        from phone_recovery import evidence
        recovery = evidence(con)
    verified = bool(recovery and survives_restart and _postgres_configured())
    return {
        'external_file_roundtrip_verified': bool(recovery),
        'recovery_evidence': recovery,
        'independent_disaster_recovery_verified': False,
        'probe_armed': bool(row),
        'armed_at': row['armed_at'] if row else None,
        'different_process_boot_observed': survives_restart,
        'database_path_configured': configured,
        'database_path': None if _postgres_configured() else str(Path(_db_path()).resolve()),
        'restart_persistence_verified': survives_restart,
        'postgres_restart_readback_verified': survives_restart and _postgres_configured(),
        'sqlite_restart_readback_verified': survives_restart and not _postgres_configured(),
        'backup_restore_verified': bool(recovery),
        'storage_backend': 'postgresql' if _postgres_configured() else 'sqlite',
        'storage_durable': verified,
        'storage_durability_note': (
            (('PostgreSQL restart and external file temporary restore verified; independent disaster recovery not verified.' if verified else 'PostgreSQL restart readback verified; backup and restore remain unverified.') if _postgres_configured() else 'SQLite restart readback verified; persistent mount and backup policy require independent verification.')
            if survives_restart else
            'Arm the probe, restart/redeploy the service, then check status. A configured path alone does not prove durability.'
        ),
        'research_only': True, 'decision': 'NO_TRADE',
        'automatic_paper_entry': False, 'automatic_trading': False,
    }


@router.post('/storage-probe/arm')
def arm_storage_probe():
    """Explicit diagnostic write. Never creates a paper trade or enables signals."""
    with _LOCK, closing(_connect()) as con, con:
        _ensure_probe(con)
        con.execute('''INSERT INTO storage_restart_probe(id,boot_id,armed_at)
            VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET
            boot_id=excluded.boot_id, armed_at=excluded.armed_at''',
            (_BOOT_ID, datetime.now(timezone.utc).isoformat()))
        con.commit()
        return _read_status(con)


@router.get('/storage-probe/status')
def storage_probe_status():
    with _LOCK, closing(_connect()) as con, con:
        return _read_status(con)


@router.post('/storage-probe/logical-restore-drill')
def logical_restore_drill():
    """Bounded, non-destructive logical snapshot drill; returns metadata only."""
    from backup_restore import snapshot, restore_drill
    from fastapi import HTTPException
    if not _postgres_configured():
        raise HTTPException(409, 'POSTGRES_REQUIRED')
    try:
        with _LOCK, closing(_connect()) as con, con:
            con.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            data = snapshot(con)
        return restore_drill(data)
    except Exception:
        raise HTTPException(503, 'LOGICAL_RESTORE_DRILL_FAILED') from None

@router.post('/storage-probe/postgres-restore-drill')
def postgres_restore_drill():
    from fastapi import HTTPException
    from storage_recovery import run_drill
    if not _postgres_configured():
        raise HTTPException(409, 'POSTGRES_REQUIRED')
    try:
        with _LOCK, closing(_connect()) as con:
            return run_drill(con)
    except Exception:
        raise HTTPException(503, 'POSTGRES_RESTORE_DRILL_FAILED') from None

from phone_recovery import register
register(router)
