"""Authenticated, isolated evidence archive. Persistence is not certification."""
import os, json, hashlib, hmac
from contextlib import contextmanager

def authorized(token):
    secret=os.getenv('NST_RECOVERY_TOKEN','')
    return bool(secret and token and hmac.compare_digest(secret.encode(),token.encode()))

@contextmanager
def connection():
    import psycopg
    from psycopg.conninfo import conninfo_to_dict
    url=os.environ['NST_PAPER_DATABASE_URL']
    mode=conninfo_to_dict(url).get('sslmode','require')
    if mode not in ('require','verify-ca','verify-full'): raise ValueError('TLS required')
    with psycopg.connect(url,sslmode=mode,connect_timeout=8,prepare_threshold=None,options='-c statement_timeout=10000') as con:
        con.execute('SELECT pg_advisory_xact_lock(735912432)')
        con.execute('CREATE TABLE IF NOT EXISTS nst_r1_evidence (id TEXT PRIMARY KEY, payload TEXT NOT NULL, report TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now())')
        con.execute('ALTER TABLE nst_r1_evidence ENABLE ROW LEVEL SECURITY')
        yield con

def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False,ensure_ascii=True)

def save(payload,report):
    raw=canonical(payload); digest=hashlib.sha256(raw.encode()).hexdigest()
    if len(raw)>4_000_000: raise ValueError('canonical evidence too large')
    with connection() as con:
        existing=con.execute('SELECT id FROM nst_r1_evidence WHERE id=%s',(digest,)).fetchone()
        if not existing and con.execute('SELECT count(*) FROM nst_r1_evidence').fetchone()[0]>=250: raise ValueError('archive capacity reached')
        con.execute('INSERT INTO nst_r1_evidence(id,payload,report) VALUES (%s,%s,%s) ON CONFLICT (id) DO NOTHING',(digest,raw,canonical(report)))
    return digest

def read(digest):
    with connection() as con:
        row=con.execute('SELECT payload,report FROM nst_r1_evidence WHERE id=%s',(digest,)).fetchone()
    if not row: return None
    if hashlib.sha256(row[0].encode()).hexdigest()!=digest: raise ValueError('integrity failure')
    report=json.loads(row[1]); report.update(persisted=True,evidence_id=digest)
    return {'evidence_id':digest,'comparison_report':report,'payload_integrity_verified':True,'persisted':True,'certified':False}
