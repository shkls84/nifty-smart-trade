"""Read-only consolidated evidence; no certification from self-reported data."""
import json
from pathlib import Path

def evidence(d,j):
    try:
        archive=json.loads(Path(__file__).with_name('r1_archive_evidence.json').read_text())
    except (OSError,ValueError):
        archive={'blockers':['ARCHIVE_EVIDENCE_UNAVAILABLE']}
    f=d.get('frozen_trigger_observation') or {}
    q=d.get('quote_diagnostics') or {}
    return {'build':'R1-build29-evidence','historical_archive':archive,
        'external_execution':{'verified':False,'required':'Independent broker fill and order reconciliation; no real order required for diagnostics','paper_journal_available':j.get('mode')=='manual_paper_journal'},
        'live':{'verified':False,'observation_id':d.get('observation_id'),'failure_category':d.get('failure_category'),'candle_freshness':d.get('candle_freshness'),'anchor_match':f.get('anchor_match_observed') is True,'contract_minute_match':f.get('contract_and_minute_match') is True,'quote_reasons':q.get('reasons',[]),'daily_limit':f.get('daily_limit'),'blockers':sorted(set((d.get('blockers') or [])+(f.get('blockers') or [])))},
        'research_only':True,'automatic_trading':False}
