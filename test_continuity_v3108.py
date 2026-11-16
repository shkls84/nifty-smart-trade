from datetime import datetime,timezone,date
from history_backfill import combine_history
from continuity_readiness import summarize_continuity
from test_history_backfill import bars

def test_complete_indicator_history_still_blocks_signal():
    r=combine_history([bars(date(2026,11,12)),bars(date(2026,11,13))],bars(date(2026,11,16),375),now=datetime(2026,11,16,11,0,tzinfo=timezone.utc))
    r.update(instrument_key="NSE_INDEX|Nifty 50",history_sessions_complete=2,history_sessions_requested=2,backfill_complete=True,sessions=[],persistence_durable=False)
    x=summarize_continuity(r,now=datetime(2026,11,16,11,0,tzinfo=timezone.utc))
    assert x["indicator_continuity_ready"]
    assert x["timeframes"]["15"]["indicator_ready"]["ema50"]
    assert x["decision"]=="NO_TRADE" and not x["signal_ready"]
    assert "OPTION_PREMIUM_PROVENANCE_UNVERIFIED" in x["readiness_flags"]

def test_missing_history_fails_closed():
    r={"timeframes":{},"quality_flags":["GAP"],"backfill_complete":False}
    x=summarize_continuity(r)
    assert not x["indicator_continuity_ready"] and not x["signal_ready"]
    assert "HISTORY_BACKFILL_INCOMPLETE" in x["readiness_flags"]
    assert "INDICATORS_INCOMPLETE_15M" in x["readiness_flags"]

def test_no_automatic_execution_even_if_claimed_reconciled():
    r={"timeframes":{},"quality_flags":[],"backfill_complete":True,"independently_reconciled":True,"persistence_durable":True}
    x=summarize_continuity(r)
    assert x["decision"]=="NO_TRADE" and x["automatic_trading"] is False
