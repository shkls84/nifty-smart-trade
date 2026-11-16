"""Read-only multi-session indicator continuity and conservative readiness gates."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
IST=ZoneInfo("Asia/Kolkata")
INDICATORS=("ema9","ema21","ema50","rsi14","macd_line","macd_signal","macd_histogram","atr14")

def summarize_continuity(backfilled, now=None):
    now=now or datetime.now(timezone.utc)
    now_ist=now.astimezone(IST)
    sessions=backfilled.get("sessions",[])
    completed=[s for s in sessions if s.get("status")=="COMPLETE"]
    flags=[]
    missing_sessions=backfilled.get("missing_sessions",[s.get("date") for s in sessions if s.get("status")!="COMPLETE"])
    if not backfilled.get("backfill_complete"):
        flags.append("HISTORY_BACKFILL_INCOMPLETE")
    if backfilled.get("quality_flags"):
        flags.append("CANDLE_QUALITY_UNVERIFIED")
    if not backfilled.get("independently_reconciled",False):
        flags.append("INDEPENDENT_RECONCILIATION_MISSING")
    if not backfilled.get("persistence_durable",False):
        flags.append("DURABLE_HISTORY_NOT_CONFIRMED")
    tf={}
    for period in ("1","5","15"):
        entry=backfilled.get("timeframes",{}).get(period,{})
        bars=entry.get("candles",[])
        analysis=entry.get("analysis",{})
        ready={k:analysis.get(k) is not None for k in INDICATORS}
        latest=bars[-1].get("timestamp") if bars else None
        age=None
        if latest:
            try:
                dt=datetime.fromisoformat(latest.replace("Z","+00:00"))
                if dt.tzinfo is not None:
                    age=max(0,int((now-dt.astimezone(timezone.utc)).total_seconds())-int(period)*60)
            except (ValueError,TypeError):
                pass
        if not all(ready.values()):flags.append("INDICATORS_INCOMPLETE_"+period+"M")
        tf[period]={"complete_count":entry.get("complete_count",0),"last_closed":latest,"age_seconds":age,
                    "indicator_ready":ready,"all_indicators_ready":all(ready.values()),
                    "trend_observation":entry.get("trend_observation","INSUFFICIENT_DATA"),"analysis":analysis}
    # Option contract quote provenance, verified freshness, and forward tests are not yet proven.
    flags.extend(("OPTION_PREMIUM_PROVENANCE_UNVERIFIED","FORWARD_TEST_NOT_VALIDATED"))
    return {"instrument_key":backfilled.get("instrument_key"),"history_sessions_complete":backfilled.get("history_sessions_complete",0),
        "history_sessions_requested":backfilled.get("history_sessions_requested",0),"sessions":sessions,
        "verified_closed_dates_skipped":backfilled.get("verified_closed_dates_skipped",[]),
        "missing_sessions":missing_sessions,"history_repair_status":backfilled.get("history_repair_status","ACTION_REQUIRED" if missing_sessions else "UNKNOWN"),
        "history_backfill_complete":bool(backfilled.get("backfill_complete")),"timeframes":tf,
        "readiness_flags":sorted(set(flags)),"indicator_continuity_ready":all(v["all_indicators_ready"] for v in tf.values()) and bool(backfilled.get("backfill_complete")) and not backfilled.get("quality_flags"),
        "signal_ready":False,"decision":"NO_TRADE","research_only":True,"automatic_trading":False,"automatic_paper_entry":False}
