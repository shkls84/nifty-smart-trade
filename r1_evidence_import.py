"""Stateless, bounded evidence comparison. Uploaded claims never certify provenance."""
from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import HTMLResponse
from r1_reconciliation import compare_candles, compare_fills
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import json
from r1_evidence_audit import audit
from r1_validation_batch import audit_batch
from starlette.concurrency import run_in_threadpool
from r1_evidence_store import authorized, save, read
router=APIRouter()
LIMIT=4_000_000

def reconcile(payload):
    if not isinstance(payload,dict): raise ValueError('object required')
    kind=payload.get('kind')
    a,b=payload.get('primary'),payload.get('reference')
    if not isinstance(a,list) or not isinstance(b,list) or not a or not b or max(len(a),len(b))>10000: raise ValueError('nonempty arrays, maximum 10000 rows each')
    if not all(isinstance(r,dict) for r in a+b): raise ValueError('rows must be objects')
    if kind=='candles':
        instrument=payload.get('instrument'); interval=payload.get('interval_minutes')
        if not isinstance(instrument,str) or not instrument.strip() or type(interval)!=int or interval not in (1,5,15): raise ValueError('instrument and interval required')
        if any(r.get('instrument')!=instrument for r in a+b): raise ValueError('instrument mismatch')
        result=compare_candles(a,b)
        if 'error' not in result:
            tz=ZoneInfo('Asia/Kolkata')
            def session_gaps(rows):
                times=sorted(datetime.fromisoformat(r['timestamp']).astimezone(tz) for r in rows)
                return sum(1 for x,y in zip(times,times[1:]) if x.date()==y.date() and y-x!=timedelta(minutes=interval))
            gaps=session_gaps(a)
            result['reference_interval_discontinuities']=session_gaps(b)
            result.update({'interval_discontinuities':gaps,'coverage_certified':False,'contract_listing_verified':False})
    elif kind=='fills':
        def keyed(rows):
            out={}
            for r in rows:
                k=r.get('fill_id')
                if not isinstance(k,str) or not k.strip() or k in out: raise ValueError('unique fill_id required')
                out[k]=r
            return out
        x,y=keyed(a),keyed(b); common=x.keys()&y.keys()
        bad=sum(not compare_fills(x[k],y[k])['matched'] for k in common)
        result={'compared':len(common),'mismatches':bad,'missing_reference':len(x.keys()-y.keys()),'missing_primary':len(y.keys()-x.keys()),'matched':bool(common) and x.keys()==y.keys() and bad==0,'broker_provenance_verified':False}
    else: raise ValueError('kind must be candles or fills')
    result['audit']=audit(payload,result)
    result['batch_validation']=audit_batch(payload,result)
    return {'build':'R1-build35-validation-batch','kind':kind,'comparison':result,'certified':False,'research_only':True,'automatic_trading':False,'decision':'NO_TRADE','persisted':False}

@router.post('/api/r1-evidence/compare')
async def compare(request:Request):
    buf=bytearray()
    async for chunk in request.stream():
        if len(buf)+len(chunk)>LIMIT: raise HTTPException(413,'maximum 4 MB')
        buf.extend(chunk)
    try:
        payload=json.loads(buf)
        report=await run_in_threadpool(reconcile,payload)
        if request.query_params.get('persist')=='1':
            if not authorized(request.headers.get('x-evidence-token')): raise HTTPException(403,'Evidence token required')
            if report['comparison'].get('error'): raise HTTPException(400,'Invalid evidence')
            try: report['evidence_id']=await run_in_threadpool(save,payload,report)
            except Exception: raise HTTPException(503,'Evidence storage failed')
            report['persisted']=True
        return report
    except (ValueError,TypeError,KeyError,OverflowError) as e: raise HTTPException(400,str(e))

@router.get('/api/r1-evidence/record/{digest}')
def record(digest:str,request:Request):
    if not authorized(request.headers.get('x-evidence-token')): raise HTTPException(403,'Evidence token required')
    if len(digest)!=64 or any(c not in '0123456789abcdef' for c in digest): raise HTTPException(400,'Invalid evidence ID')
    try: result=read(digest)
    except Exception: raise HTTPException(503,'Evidence readback failed')
    if result is None: raise HTTPException(404,'Evidence not found')
    return result

@router.get('/r1-evidence',response_class=HTMLResponse)
def dashboard():
    return '''<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1"><title>NST Evidence Lab</title><style>body{font:16px system-ui;max-width:760px;margin:24px auto;padding:16px}button,input{margin:10px 0}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style><h2>NST R1 Evidence Lab</h2><p>Research only. Compare a JSON evidence bundle locally on the server; optional authenticated persistence; no trade authorization. Candle rows require instrument, timestamp, open, high, low, close. Fill rows require fill_id, order_id, instrument, side, quantity, price.</p><p>Bundle keys: kind (candles or fills), primary, reference; candles also require instrument and interval_minutes (1, 5, 15).</p><input type="file" id="f" accept=".json"><br><p><input type="password" id="token" placeholder="Existing recovery token (optional)"><label><input type="checkbox" id="persist"> Save evidence</label></p><button id="run">Compare evidence</button> <a href="/api/r1-acceptance">Acceptance report</a><p><input id="digest" placeholder="Saved evidence ID"><button id="read">Verify saved evidence</button></p><pre id="out"></pre><script>document.getElementById('run').onclick=async()=>{const f=document.getElementById('f').files[0],o=document.getElementById('out');if(!f||f.size>4000000){o.textContent='Select JSON up to 4 MB';return}try{const r=await fetch('/api/r1-evidence/compare'+(document.getElementById('persist').checked?'?persist=1':''),{method:'POST',headers:{'Content-Type':'application/json','x-evidence-token':document.getElementById('token').value},body:await f.text()});const data=await r.json();if(data.evidence_id)document.getElementById('digest').value=data.evidence_id;o.textContent=JSON.stringify(data,null,2)}catch(e){o.textContent=String(e)}};document.getElementById('read').onclick=async()=>{try{const r=await fetch('/api/r1-evidence/record/'+encodeURIComponent(document.getElementById('digest').value),{headers:{'x-evidence-token':document.getElementById('token').value}});document.getElementById('out').textContent=JSON.stringify(await r.json(),null,2)}catch(e){document.getElementById('out').textContent=String(e)}};</script>'''
