import asyncio
from datetime import date
from unittest.mock import AsyncMock, Mock
import pytest
import main, manual_signal_engine, readiness_r1, option_subscription, r1_live_premium

@pytest.mark.parametrize('matched',[True,False])
def test_readonly_preview_identity(monkeypatch,matched):
    monkeypatch.setattr(main,'_warmup_mtf_diagnostics',AsyncMock(return_value={}))
    monkeypatch.setattr(main,'option_chain',AsyncMock(return_value={'data':[]}))
    monkeypatch.setattr(main,'_reject_expired_expiry',lambda _:None)
    monkeypatch.setattr(manual_signal_engine,'assess',lambda *a:dict(candidate_side='CE',strike=25000,blockers=[],parameters={'observed_ask':100}))
    monkeypatch.setattr(readiness_r1,'candle_freshness',lambda _:dict(gate_passed=True,blockers=[]))
    monkeypatch.setattr(main,'get_json',AsyncMock(return_value={'data':[]}))
    monkeypatch.setattr(option_subscription,'resolve_contract',lambda *a,**k:'NSE_FO|123')
    sub=option_subscription.option_subscription
    monkeypatch.setattr(sub,'snapshot',lambda:{'instrument_key':'NSE_FO|123' if matched else 'NSE_FO|456'})
    select=Mock(); monkeypatch.setattr(sub,'select',select)
    collect=AsyncMock(return_value={'instrument_key':'NSE_FO|123'}); monkeypatch.setattr(r1_live_premium,'collect',collect)
    result=asyncio.run(main._manual_signal_diagnostics(date(2026,12,1),select_contract=False))
    select.assert_not_called()
    assert collect.await_count==int(matched)
    assert bool(result['premium_preview'])==matched
    assert result['frozen_trigger_observation']['decision']=='NO_TRADE'
