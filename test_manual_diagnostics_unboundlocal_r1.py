"""Regression: read-only diagnostics must not raise UnboundLocalError."""
import asyncio
from datetime import date
from unittest.mock import AsyncMock
import main

def test_read_only_diagnostics_uses_existing_subscription(monkeypatch):
    monkeypatch.setattr(main, '_warmup_mtf_diagnostics', AsyncMock(return_value={'warmup':{}, 'reconciliation':{}}))
    monkeypatch.setattr(main, 'option_chain', AsyncMock(return_value={'data': []}))
    monkeypatch.setattr(main, '_reject_expired_expiry', lambda expiry: None)
    import manual_signal_engine
    monkeypatch.setattr(manual_signal_engine, 'assess', lambda *args: {'candidate_side':None, 'strike':None, 'blockers':[]})
    result=asyncio.run(main._manual_signal_diagnostics(date(2026,11,23),select_contract=False))
    assert isinstance(result['option_subscription'],dict)
    assert 'instrument_key' in result['option_subscription']
