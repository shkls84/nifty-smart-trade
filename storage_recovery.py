"""Bounded journal export and PostgreSQL TEMP-table restore. No live writes.
Run locally with the database URL supplied through a hidden prompt.
"""
import argparse
import getpass
import json
import os
from pathlib import Path
from contextlib import closing
from backup_restore import TABLES, digest, snapshot

COLUMNS = {
 'paper_trades': 'id created_at instrument_key option_type strike expiry entry_price stop_loss target1 target2 target3 quantity quote_time quote_source status exit_price closed_at note'.split(),
 'paper_marks': 'id trade_id observed_at premium source'.split(),
 'storage_restart_probe': 'id boot_id armed_at'.split(),
}

def validate(data):
    if not isinstance(data, dict) or set(data) != set(TABLES):
        raise ValueError('invalid tables')
    for t in TABLES:
        if not isinstance(data[t], list) or len(data[t]) > 10000:
            raise ValueError('invalid row count')
        if any(not isinstance(r, dict) or set(r) != set(COLUMNS[t]) for r in data[t]):
            raise ValueError('invalid columns')
    digest(data)
    return data

def export_file(path, data):
    validate(data)
    payload = json.dumps({'format':1,'sha256':digest(data),'data':data}, allow_nan=False).encode()
    if len(payload)>32*1024*1024: raise ValueError('backup too large')
    fd=os.open(path, os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600)
    with os.fdopen(fd,'wb') as f:
        f.write(payload); f.flush(); os.fsync(f.fileno())
    return digest(data)

def read_file(path):
    with open(path,'rb') as f: raw=f.read(32*1024*1024+1)
    if len(raw)>32*1024*1024: raise ValueError('backup too large')
    p=json.loads(raw)
    if p.get('format')!=1 or digest(validate(p['data']))!=p.get('sha256'):
        raise ValueError('backup integrity failure')
    return p['data']

def synthetic():
    t=dict(zip(COLUMNS['paper_trades'], ['NST-DRILL','2026-01-01T00:00:00Z','TEST','CE',25000.,'2026-01-02',100.,93.,106.,110.,115.,1,'2026-01-01T00:00:00Z','SYNTHETIC','OPEN',None,None,'TEST ONLY']))
    return {'paper_trades':[t], 'paper_marks':[dict(zip(COLUMNS['paper_marks'],[1,'NST-DRILL','2026-01-01T00:01:00Z',106.,'SYNTHETIC']))], 'storage_restart_probe':[{'id':1,'boot_id':'TEST','armed_at':'TEST'}]}

def pg_restore(con, data):
    validate(data)
    # Explicit pg_temp qualification prevents accidental writes to production.
    raw=con.raw
    with raw.transaction():
        for t in TABLES:
            raw.execute(f'CREATE TEMP TABLE nst_restore_{t} (LIKE public.{t} INCLUDING CONSTRAINTS INCLUDING INDEXES) ON COMMIT DROP')
        raw.execute('ALTER TABLE pg_temp.nst_restore_paper_marks ADD FOREIGN KEY (trade_id) REFERENCES pg_temp.nst_restore_paper_trades(id)')
        for t in TABLES:
            cols=COLUMNS[t]
            for r in data[t]:
                raw.execute(f'INSERT INTO pg_temp.nst_restore_{t} ({",".join(cols)}) VALUES ({",".join(["%s"]*len(cols))})',tuple(r[c] for c in cols))
        restored={t:[dict(r) for r in raw.execute(f'SELECT * FROM pg_temp.nst_restore_{t} ORDER BY id').fetchall()] for t in TABLES}
        if digest(restored)!=digest(data): raise ValueError('restore mismatch')
    return {'sha256':digest(data),'counts':{t:len(data[t]) for t in TABLES},'postgres_temp_restore_verified':True}

def run_drill(con):
    con.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
    data=validate(snapshot(con)); con.commit()
    actual=pg_restore(con,data)
    sample=pg_restore(con,synthetic())
    return {'actual':actual,'synthetic':sample,'restore_target':'postgresql_session_temp_tables','external_backup_verified':False,'backup_restore_verified':False,'research_only':True,'automatic_trading':False,'decision':'NO_TRADE'}

def main():
    p=argparse.ArgumentParser(); p.add_argument('action',choices=['export','restore']); p.add_argument('file',type=Path); a=p.parse_args()
    from postgres_storage import connect
    url=getpass.getpass('Supabase session pooler URI (hidden): ')
    with closing(connect(url)) as con:
        if a.action=='export':
            con.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY'); data=validate(snapshot(con)); con.commit()
            result={'sha256':export_file(a.file,data),'counts':{t:len(data[t]) for t in TABLES}}
        else:
            result=pg_restore(con,read_file(a.file)); result['synthetic']=pg_restore(con,synthetic())
        print(json.dumps(result))
if __name__=='__main__':
    try: main()
    except Exception: raise SystemExit('Recovery operation failed; check configuration and file integrity.') from None
