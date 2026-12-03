"""Read-only acceptance gate; no broker orders or paper writes."""
from datetime import datetime, timedelta
from strategy40_r1 import IST, stamp
BUILD='R1-build49-acceptance'

def acceptance(result, now):
    out=dict(result,build=BUILD,research_only=True,automatic_trading=False,decision='NO_TRADE',signal_ready=False,execution_limit_verified=False,external_execution_verified=False)
    blockers=list(result.get('blockers') or [])
    c=result.get('shadow_candidate')
    fresh=False
    if c:
        try:
            age=now.astimezone(IST)-stamp(c['as_of'])
            fresh=timedelta(0)<=age<=timedelta(minutes=6) and stamp(c['as_of']).date()==now.astimezone(IST).date()
        except (TypeError,ValueError,KeyError,AttributeError): pass
        if not fresh:
            out['shadow_candidate']=None; out['signal_identity']=None; out['status']='BLOCKED'; blockers.append('SHADOW_OBSERVATION_STALE_OR_INVALID')
    audit=result.get('candle_coverage') or {}
    daily=result.get('daily_limit') or {}
    out['acceptance']={'session_coverage_passed':audit.get('gate_passed') is True,'shadow_freshness_passed':fresh,'paper_limit_observed_unused':daily.get('status')=='PAPER_LIMIT_UNUSED','persistent_duplicate_execution_verified':False,'broker_execution_limit_verified':False,'live_certification_verified':False,'manual_trading_ready':False}
    out['blockers']=list(dict.fromkeys(blockers+['PERSISTENT_EXECUTION_DEDUP_UNVERIFIED','LIVE_CERTIFICATION_PENDING','BROKER_EXECUTION_LIMIT_UNVERIFIED']))
    return out
