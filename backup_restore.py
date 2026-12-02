"""Logical journal snapshot and isolated restore drill; no live rows modified."""
import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from uuid import uuid4

TABLES = ('paper_trades', 'paper_marks', 'storage_restart_probe')

def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()

def snapshot(con):
    return {t: [dict(r) for r in con.execute(f'SELECT * FROM {t} ORDER BY id LIMIT 10001').fetchall()] for t in TABLES}

def restore_drill(data):
    if set(data) != set(TABLES) or any(len(v)>10000 for v in data.values()):
        raise ValueError('snapshot scope or size invalid')
    # Isolated SQLite logical-record restore, not a PostgreSQL disaster recovery test.
    with closing(sqlite3.connect(':memory:')) as target:
        target.execute('PRAGMA foreign_keys=ON')
        target.execute('CREATE TABLE paper_trades(id TEXT PRIMARY KEY, payload TEXT NOT NULL)')
        target.execute('CREATE TABLE paper_marks(id INTEGER PRIMARY KEY, trade_id TEXT NOT NULL REFERENCES paper_trades(id), payload TEXT NOT NULL)')
        target.execute('CREATE TABLE storage_restart_probe(id INTEGER PRIMARY KEY, payload TEXT NOT NULL)')
        for t in TABLES:
            for row in data[t]:
                payload=json.dumps(row, sort_keys=True, allow_nan=False)
                if t=='paper_marks':
                    target.execute('INSERT INTO paper_marks VALUES(?,?,?)',(row['id'],row['trade_id'],payload))
                else:
                    target.execute(f'INSERT INTO {t} VALUES(?,?)',(row['id'],payload))
        target.commit()
        restored={t:[json.loads(r[0]) for r in target.execute(f'SELECT payload FROM {t} ORDER BY id')] for t in TABLES}
        if digest(data)!=digest(restored):
            raise ValueError('restore digest mismatch')
    return {'logical_restore_verified':True,'snapshot_sha256':digest(data),'counts':{t:len(data[t]) for t in TABLES},'drill_id':str(uuid4()),'verified_at':datetime.now(timezone.utc).isoformat(),'restore_target':'isolated_in_memory_sqlite','backup_restore_verified':False,'external_backup_verified':False,'postgres_restore_verified':False,'research_only':True,'automatic_trading':False,'decision':'NO_TRADE'}
