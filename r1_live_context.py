"""Same-session index filter observation using the existing backtest implementation."""
from datetime import datetime,timedelta
from math import isfinite
from strategy26_r1 import index_context, IST

def observe(mtf, side, now):
    safe=dict(research_only=True,decision='NO_TRADE',signal_ready=False,filter_passed=False)
    if side is None:
        return dict(safe,status='INDEX_FILTER_NOT_APPLICABLE',reason='NO_DIRECTIONAL_CANDIDATE')
    try:
        if now.tzinfo is None or side not in ('CE','PE'): raise ValueError()
        now=now.astimezone(IST); cutoff=now.replace(second=0,microsecond=0)
        start=cutoff.replace(hour=9,minute=15)
        if not start<=cutoff<start+timedelta(minutes=375): raise ValueError()
        rows=mtf['timeframes']['1']['candles']; bars=[]
        for row in rows:
            t=datetime.fromisoformat(row['timestamp'].replace('Z','+00:00'))
            if t.tzinfo is None: raise ValueError()
            t=t.astimezone(IST)
            if t.date()!=now.date() or t>=cutoff: continue
            v=tuple(row[k] for k in ('open','high','low','close'))
            if not all(type(x) in (float,int) and isfinite(x) and x>0 for x in v) or not v[2]<=min(v[0],v[3])<=max(v[0],v[3])<=v[1]: raise ValueError()
            bars.append((t,v))
        if [t for t,_ in bars]!=[start+timedelta(minutes=i) for i in range(int((cutoff-start).total_seconds()/60))]: raise ValueError('INDEX_MINUTE_GAP')
        ctx=index_context(bars,cutoff,side)
        passed=bool(ctx.get('aligned') and ctx.get('trending') and (side=='PE' or ctx.get('breakout')) and cutoff.hour*60+cutoff.minute>=645)
        return dict(safe,context=ctx,filter_passed=passed,status='INDEX_FILTER_ONLY',as_of=cutoff.isoformat())
    except (ValueError,TypeError,KeyError,AttributeError,OverflowError) as exc:
        return dict(safe,status='INDEX_CONTEXT_UNAVAILABLE',error_code=str(exc) if str(exc)=='INDEX_MINUTE_GAP' else type(exc).__name__)

def anchors(mtf, side, now):
    from strategy_comparison_r1 import event_at
    if side not in ('CE','PE') or now.tzinfo is None: return []
    cutoff=now.astimezone(IST).replace(second=0,microsecond=0)
    if not 645<=cutoff.hour*60+cutoff.minute<930: return []
    return [e for i in range(11 if side=='PE' else 5)
            for t in [cutoff-timedelta(minutes=i)]
            if t.hour*60+t.minute>=645 and t.minute%5==0
            for e in event_at(mtf,t) if e['side']==side
            and (side!='CE' or observe(mtf,side,t).get('filter_passed'))]

def _recent_ce(anchor, observation):
    try:
        a,b=(datetime.fromisoformat(x) for x in (anchor,observation))
        return (a.tzinfo is not None and b.tzinfo is not None
                and a.astimezone(IST).date()==b.astimezone(IST).date()
                and a.astimezone(IST).minute%5==0 and a.second==0 and a.microsecond==0
                and timedelta(0)<=b-a<timedelta(minutes=5))
    except (TypeError,ValueError):
        return False

def combine(result):
    index=result.get('index_filter_observation') or {}
    premium=result.get('premium_preview') or {}
    sub=result.get('option_subscription') or {}
    side=result.get('candidate_side')
    matched=bool(premium.get('instrument_key') and premium.get('instrument_key')==sub.get('instrument_key') and index.get('as_of') and index.get('as_of')==premium.get('as_of'))
    observed=bool(side in ('CE','PE') and matched and index.get('filter_passed') and (side=='CE' or premium.get('premium_confirmation_observed')))
    candidates=result.get('event_anchor_candidates') or []
    verified=bool(matched and (any(e.get('side')=='CE' and _recent_ce(e.get('timestamp'),index.get('as_of')) for e in candidates) if side=='CE' else any(e in candidates and e.get('side')=='PE' for e in premium.get('confirmed_anchors',[])) if side=='PE' else False))
    return dict(research_only=True,decision='NO_TRADE',signal_ready=False,automatic_trading=False,anchor_match_observed=verified,anchor_candidates=result.get('event_anchor_candidates',[]),filters_observed=observed,contract_and_minute_match=matched,event_anchor_verified=False,blockers=['LIVE_EVENT_ANCHOR_UNVERIFIED','DAILY_LIMIT_NOT_CERTIFIED','LIVE_END_TO_END_SIGNAL_CERTIFICATION_PENDING'])
