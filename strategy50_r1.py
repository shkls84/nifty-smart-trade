"""Passive, bounded diagnostic evidence; never authorizes trading."""
from datetime import datetime
from strategy49_r1 import acceptance
from strategy48_r1 import report as coverage_report
from strategy45_r1 import report as shadow_report
from strategy40_r1 import stamp, positive
BUILD='R1-build50-live-evidence'
def obj(x): return x if isinstance(x,dict) else {}
def flag(x): return x if type(x) is bool else None
def code(x): return x if isinstance(x,str) and len(x)<=100 and all(c.isalnum() or c in '_- ' for c in x) else None
def evidence(s):
    s=obj(s); idx=obj(s.get('index_filter_observation')); ctx=obj(idx.get('context')); frames=obj(ctx.get('frames')); p=obj(s.get('premium_preview')); sub=obj(s.get('option_subscription')); chain=obj(s.get('strategy41_chain')); q=obj(s.get('quote_diagnostics')); side=s.get('candidate_side'); side=side if side in ('CE','PE') else None
    reasons=[]
    if idx.get('filter_passed') is not True:
        if ctx.get('status')!='OK': reasons.append('INDEX_CONTEXT_NOT_READY')
        else:
            if ctx.get('aligned') is not True: reasons.append('EMA_ALIGNMENT_NOT_MET')
            if ctx.get('trending') is not True: reasons.append('EFFICIENCY_THRESHOLD_NOT_MET')
            if side=='CE' and ctx.get('breakout') is not True: reasons.append('CE_BREAKOUT_NOT_MET')
        if not reasons: reasons.append('INDEX_WINDOW_OR_OTHER_FILTER_NOT_MET')
    def match(a,b): return bool(isinstance(a,str) and a and a==b)
    def time_match(a,b):
        try: return stamp(a)==stamp(b)
        except (ValueError,TypeError,AttributeError): return False
    lo,hi,strike=chain.get('spot_min'),chain.get('spot_max'),s.get('strike')
    itm=None
    if side and all(positive(v) for v in (lo,hi,strike)) and lo<=hi: itm=strike<lo if side=='CE' else strike>hi
    return dict(index=dict(status=code(idx.get('status')),context_status=code(ctx.get('status')),error=code(idx.get('error_code')),passed=flag(idx.get('filter_passed')),reasons=reasons,frames={n:dict(aligned=flag(obj(frames.get(n)).get('aligned')),efficiency=obj(frames.get(n)).get('efficiency') if positive(obj(frames.get(n)).get('efficiency')) or obj(frames.get(n)).get('efficiency')==0 else None,breakout=flag(obj(frames.get(n)).get('breakout'))) for n in ('5','15')}),premium=dict(present=bool(p),error_type=code(s.get('premium_preview_error')),error_code=code(s.get('premium_preview_error_code')),contract_matches=match(p.get('instrument_key'),sub.get('instrument_key')),minute_matches=time_match(p.get('as_of'),idx.get('as_of')),confirmation=flag(p.get('premium_confirmation_observed'))),contract=dict(side=side,strike=strike if positive(strike) else None,itm_observed=itm,chain_resolved_match=match(chain.get('instrument_key'),s.get('strategy41_resolved_key')),subscription_resolved_match=match(sub.get('instrument_key'),s.get('strategy41_resolved_key'))),quote=dict(reasons=[v for v in (q.get('reasons') or []) if code(v)] if isinstance(q.get('reasons'),list) else [],freshness_gate=flag(obj(s.get('candidate_freshness')).get('gate_passed'))),anchor_count=len(s['event_anchor_candidates']) if isinstance(s.get('event_anchor_candidates'),list) else None)
def report(snapshot,opened,now):
    out=acceptance(coverage_report(shadow_report(snapshot,opened),snapshot),now)
    out['build']=BUILD
    out['live_evidence']=evidence(snapshot) if opened and snapshot is not None else None
    return out
