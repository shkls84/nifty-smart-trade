"""Read-only shadow integration of Build 39 shortlist. Never authorizes orders."""
from datetime import datetime, timedelta
from math import isfinite
from zoneinfo import ZoneInfo
BUILD='R1-build40-shadow-integration'
IST=ZoneInfo('Asia/Kolkata')
RULES={'CE':{'engulfing_breakout_ce','engulfing_strict_atr'},'PE':{'engulfing_ema_pe','engulfing_strict_atr'}}
def stamp(x):
    t=datetime.fromisoformat(x.replace('Z','+00:00'))
    if t.tzinfo is None: raise ValueError('naive timestamp')
    return t.astimezone(IST)
def positive(x): return type(x) in (int,float) and isfinite(x) and x>0

def observe(d):
    out=dict(build=BUILD,research_only=True,automatic_trading=False,decision='NO_TRADE',signal_ready=False,confidence='UNVERIFIED',shadow_candidate=None,blockers=['INDEPENDENT_CERTIFICATION_PENDING','EXTERNAL_EXECUTION_LIMIT_UNVERIFIED'])
    def blocked(reason):
        out['blockers'].append(reason); return out
    try:
        side=d.get('candidate_side'); idx=d.get('index_filter_observation') or {}; p=d.get('premium_preview') or {}; sub=d.get('option_subscription') or {}; params=d.get('parameters') or {}; trigger=d.get('frozen_trigger_observation') or {}
        if side not in RULES: return blocked('NO_DIRECTION')
        if not (d.get('candle_freshness') or {}).get('gate_passed'): return blocked('CANDLE_FRESHNESS_BLOCKED')
        if not idx.get('filter_passed'): return blocked('INDEX_FILTER_BLOCKED')
        t=stamp(idx['as_of']); key=p.get('instrument_key')
        if not key or key!=sub.get('instrument_key') or stamp(p['as_of'])!=t: return blocked('PREMIUM_IDENTITY_OR_TIME_MISMATCH')
        if not 645<=t.hour*60+t.minute<930: return blocked('OUTSIDE_POLICY_WINDOW')
        if (trigger.get('daily_limit') or {}).get('status')!='PAPER_LIMIT_UNUSED': return blocked('PAPER_LIMIT_BLOCKED')
        anchors=d.get('event_anchor_candidates') or []
        candidates=anchors if side=='CE' else [e for e in p.get('confirmed_anchors',[]) if e in anchors]
        selected=[]
        for e in candidates:
            if e.get('side')!=side or e.get('rule') not in RULES[side]: continue
            delta=t-stamp(e['timestamp'])
            if (side=='CE' and delta==timedelta(0)) or (side=='PE' and timedelta(0)<delta<=timedelta(minutes=10)): selected.append(e)
        if not selected: return blocked('SHORTLIST_ANCHOR_MISSING')
        e=min(selected,key=lambda e:(stamp(e['timestamp']),e['rule']))
        ask=params.get('observed_ask'); strike=d.get('strike'); stop=p.get('stop'); targets=p.get('targets'); pct=7 if side=='CE' else 8
        if not all(positive(x) for x in (ask,strike,stop)) or not isinstance(targets,list) or len(targets)!=3 or not all(positive(x) for x in targets): return blocked('LEVELS_INVALID')
        if not stop<ask<targets[0]<targets[1]<targets[2] or abs((ask-stop)/ask*100-pct)>1e-6: return blocked('LEVELS_POLICY_MISMATCH')
        out['shadow_candidate']=dict(side=side,rule=e['rule'],anchor=e['timestamp'],as_of=t.isoformat(),instrument_key=key,strike=strike,expiry=d.get('expiry'),reference_ask=ask,stop_loss=stop,stop_pct=pct,targets=targets,preferred_target=3,conditional=e['rule']!='engulfing_breakout_ce',not_trade_authorization=True)
        return out
    except (ValueError,TypeError,KeyError,AttributeError,OverflowError): return blocked('MALFORMED_EVIDENCE')
