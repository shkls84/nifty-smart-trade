"""Read-only release evidence, never a trading authorization."""
def summarize(diagnostic, journal):
    d=diagnostic or {}; j=journal or {}; f=d.get('frozen_trigger_observation') or {}
    return {'research_only':True,'automatic_trading':False,'decision':'NO_TRADE','signal_ready':False,
            'candidate':{'side':d.get('candidate_side'),'strike':d.get('strike'),'expiry':d.get('expiry')},
            'checks':{'candle_freshness_observed':(d.get('candle_freshness') or {}).get('gate_passed') is True,
                      'event_anchor_observed':f.get('anchor_match_observed') is True,
                      'contract_minute_match':f.get('contract_and_minute_match') is True,
                      'paper_journal_available':j.get('mode')=='manual_paper_journal',
                      'paper_storage_verified':False,'external_execution_verified':False,
                      'independent_backtest_verified':False,'live_certified':False},
            'blockers':sorted(set((d.get('blockers') or [])+(f.get('blockers') or [])+['LIVE_CERTIFICATION_PENDING','INDEPENDENT_BACKTEST_PENDING','EXTERNAL_EXECUTION_UNVERIFIED','PAPER_STORAGE_UNVERIFIED']))}
