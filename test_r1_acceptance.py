import asyncio
from unittest.mock import AsyncMock
import main
from r1_acceptance import summarize

def test_never_authorizes_even_positive_observations():
    r=summarize({'decision':'CE','signal_ready':True,'frozen_trigger_observation':{'anchor_match_observed':True,'contract_and_minute_match':True}}, {'mode':'manual_paper_journal','durable_storage_verified':True})
    assert r['decision']=='NO_TRADE' and not r['signal_ready'] and not r['automatic_trading']
    assert r['checks']['event_anchor_observed'] and not r['checks']['live_certified'] and not r['checks']['paper_storage_verified']

def test_broker_failure_is_safe(monkeypatch):
    monkeypatch.setattr(main,'manual_signal_diagnostics',AsyncMock(side_effect=RuntimeError('secret')))
    import paper_tracker
    monkeypatch.setattr(paper_tracker,'paper_status',lambda: {'mode':'manual_paper_journal'})
    r=asyncio.run(main.r1_acceptance())
    assert 'LIVE_DIAGNOSTICS_UNAVAILABLE' in r['blockers'] and 'secret' not in str(r)
    assert r['checks']['paper_journal_available']
