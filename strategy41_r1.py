"""Additional fail-closed shadow checks. No execution or broker writes."""
from datetime import date, datetime
from strategy40_r1 import observe as prior, positive, stamp, IST
BUILD='R1-build41-contract-guard'

def chain_evidence(rows, side, strike, expiry):
    if side not in ('CE','PE') or not positive(strike) or not isinstance(rows,list): return None
    spots=[r.get('underlying_spot_price') for r in rows if isinstance(r,dict) and positive(r.get('underlying_spot_price'))]
    if not spots or max(spots)-min(spots)>max(spots)*0.0001: return None
    matches=[r for r in rows if isinstance(r,dict) and r.get('strike_price')==strike]
    if len(matches)!=1: return None
    row=matches[0]; contract=row.get('call_options' if side=='CE' else 'put_options') or {}
    if not isinstance(contract,dict): return None
    return dict(spot_min=min(spots),spot_max=max(spots),strike=strike,side=side,expiry=str(expiry),instrument_key=contract.get('instrument_key'),row_expiry=row.get('expiry') or row.get('expiry_date'))

def observe(d, now=None):
    out=prior(d); out['build']=BUILD
    out['external_execution_verified']=False
    out['daily_limit_scope']='PAPER_ONLY'
    c=out.get('shadow_candidate')
    if c is None: return out
    def reject(reason):
        out['shadow_candidate']=None; out['blockers'].append(reason); return out
    if not (d.get('candidate_freshness') or {}).get('gate_passed'): return reject('LIVE_QUOTE_GATE_BLOCKED')
    e=d.get('strategy41_chain') or {}
    try:
        now=now or datetime.now(IST)
        if now.tzinfo is None: return reject('INVALID_CLOCK')
        expiry=date.fromisoformat(c['expiry'])
        if expiry<now.astimezone(IST).date() or stamp(c['as_of']).date()!=now.astimezone(IST).date(): return reject('EXPIRED_OR_WRONG_SESSION')
        if e.get('expiry')!=c['expiry'] or (e.get('row_expiry') is not None and e['row_expiry']!=c['expiry']): return reject('EXPIRY_MISMATCH')
        if e.get('instrument_key')!=c['instrument_key'] or d.get('strategy41_resolved_key')!=c['instrument_key'] or e.get('strike')!=c['strike'] or e.get('side')!=c['side']: return reject('CONTRACT_IDENTITY_MISMATCH')
        lo,hi=e.get('spot_min'),e.get('spot_max')
        if not positive(lo) or not positive(hi) or lo>hi: return reject('SPOT_UNVERIFIED')
        if not (c['strike']<lo if c['side']=='CE' else c['strike']>hi): return reject('NOT_ITM')
        out['contract_guard']='PASS'; return out
    except (ValueError,TypeError,KeyError,AttributeError): return reject('CONTRACT_EVIDENCE_INVALID')
