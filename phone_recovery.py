"""Authenticated phone backup round trip; never writes journal rows."""
import os, json, hmac, hashlib
from datetime import datetime, timezone
from contextlib import closing
from fastapi import HTTPException, Request
from fastapi.responses import HTMLResponse, Response
from backup_restore import digest, snapshot, TABLES
from storage_recovery import validate, pg_restore, synthetic
MAX=32*1024*1024

def key():
    k=os.getenv('NST_RECOVERY_TOKEN','')
    if len(k)<32: raise HTTPException(503,'RECOVERY_TOKEN_NOT_CONFIGURED')
    return k.encode()

def authorize(request):
    k=key()
    if not hmac.compare_digest(request.headers.get('authorization','').encode(), b'Bearer '+k):
        raise HTTPException(401,'UNAUTHORIZED')
    return k

def signature(payload,k):
    return hmac.new(k,json.dumps(payload,sort_keys=True,separators=(',',':'),allow_nan=False).encode(),hashlib.sha256).hexdigest()

def pack(data,k):
    p={'format':1,'sha256':digest(validate(data)),'data':data,'created_at':datetime.now(timezone.utc).isoformat()}
    raw=json.dumps({'payload':p,'signature':signature(p,k)},allow_nan=False).encode()
    if len(raw)>MAX: raise ValueError('size')
    return raw

def unpack(raw,k):
    if len(raw)>MAX: raise ValueError('size')
    obj=json.loads(raw); p=obj['payload']
    if p['format']!=1 or not hmac.compare_digest(signature(p,k),obj['signature']): raise ValueError('signature')
    data=validate(p['data'])
    if digest(data)!=p['sha256']: raise ValueError('checksum')
    return p

def ensure(con):
    con.execute('CREATE TABLE IF NOT EXISTS nst_recovery_evidence (id INTEGER PRIMARY KEY CHECK(id=1), sha256 TEXT NOT NULL, verified_at TEXT NOT NULL)')
    con.execute('ALTER TABLE nst_recovery_evidence ENABLE ROW LEVEL SECURITY')
    con.commit()

def evidence(con):
    ensure(con)
    r=con.execute('SELECT sha256,verified_at FROM nst_recovery_evidence WHERE id=1').fetchone()
    return dict(r) if r else None

PAGE='''<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1"><title>NST recovery</title><style>body{font:17px system-ui;max-width:650px;margin:24px auto;padding:16px}button,input{font:inherit;margin:8px 0;padding:10px;max-width:95%}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style><h1>NST backup and restore</h1><p>Enter your recovery token (not database password). Download the backup to your phone, then select that saved file and verify. Keep it private.</p><input id="token" type="password" autocomplete="off" placeholder="Recovery token"><br><button id="download">1. Download backup</button><br><input id="file" type="file" accept=".json,application/json"><br><button id="restore">2. Verify saved backup</button><pre id="out"></pre><script>const $=id=>document.getElementById(id);const headers=()=>({Authorization:'Bearer '+$('token').value});async function run(fn){$('download').disabled=$('restore').disabled=true;try{await fn()}catch(e){$('out').textContent=String(e)}finally{$('download').disabled=$('restore').disabled=false}}$('download').onclick=()=>run(async()=>{let r=await fetch('/api/paper/recovery/export',{method:'POST',headers:headers(),cache:'no-store'});if(!r.ok)throw Error(await r.text());let u=URL.createObjectURL(await r.blob()),a=document.createElement('a');a.href=u;a.download='NST-paper-backup-'+Date.now()+'.json';a.click();$('out').textContent='Select the downloaded file below to verify.'});$('restore').onclick=()=>run(async()=>{let f=$('file').files[0];if(!f||f.size>33554432)throw Error('Select a backup under 32 MiB');let r=await fetch('/api/paper/recovery/verify',{method:'POST',headers:{...headers(),'Content-Type':'application/octet-stream'},body:f,cache:'no-store'});$('out').textContent=await r.text()});</script>'''

def register(router):
    from paper_tracker import _LOCK,_connect,_postgres_configured
    from starlette.concurrency import run_in_threadpool
    @router.get('/recovery',response_class=HTMLResponse)
    def page(): return HTMLResponse(PAGE,headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Frame-Options':'DENY'})
    @router.post('/recovery/export')
    def export(request:Request):
        k=authorize(request)
        if not _postgres_configured(): raise HTTPException(409,'POSTGRES_REQUIRED')
        try:
            with _LOCK,closing(_connect()) as con:
                con.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY'); data=snapshot(con); con.commit()
            return Response(pack(data,k),media_type='application/json',headers={'Cache-Control':'no-store','Content-Disposition':'attachment; filename="NST-paper-backup.json"'})
        except Exception: raise HTTPException(503,'EXPORT_FAILED') from None
    def verify_sync(raw,k):
        try: p=unpack(raw,k)
        except Exception: raise HTTPException(400,'BACKUP_INTEGRITY_FAILED') from None
        try:
            with _LOCK,closing(_connect()) as con:
                actual=pg_restore(con,p['data']); sample=pg_restore(con,synthetic()); ensure(con)
                now=datetime.now(timezone.utc).isoformat()
                con.execute('INSERT INTO nst_recovery_evidence(id,sha256,verified_at) VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET sha256=excluded.sha256,verified_at=excluded.verified_at',(p['sha256'],now)); con.commit()
            return {'external_file_roundtrip_verified':True,'backup_restore_verified':True,'actual':actual,'synthetic':sample,'verified_at':now,'restore_target':'postgresql_session_temp_tables','independent_disaster_recovery_verified':False,'research_only':True,'automatic_trading':False,'decision':'NO_TRADE'}
        except Exception: raise HTTPException(503,'RESTORE_FAILED') from None
    @router.post('/recovery/verify')
    async def verify(request:Request):
        k=authorize(request)
        if not _postgres_configured(): raise HTTPException(409,'POSTGRES_REQUIRED')
        raw=bytearray()
        async for chunk in request.stream():
            if len(raw)+len(chunk)>MAX: raise HTTPException(413,'BACKUP_TOO_LARGE')
            raw.extend(chunk)
        return await run_in_threadpool(verify_sync,bytes(raw),k)
