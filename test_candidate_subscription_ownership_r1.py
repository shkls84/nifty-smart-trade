"""Read-only diagnostics must not disrupt the worker's live option subscription."""
from datetime import date
from fastapi.testclient import TestClient
import main
from option_subscription import OptionSubscription
from candidate_signal_gate import apply_freshness_gate
from types import SimpleNamespace


def test_manual_diagnostics_never_requests_selection(monkeypatch):
    observed = []
    async def fake_diagnostics(expiry_date=None, *, select_contract=True):
        observed.append(select_contract)
        return {'expiry': '2026-11-23', 'candidate_side': 'PE', 'strike': 25600,
                'option_subscription': {'instrument_key': 'NSE_FO|64478'},
                'quote_diagnostics': {}, 'blockers': [], 'decision': 'NO_TRADE'}
    monkeypatch.setattr(main, '_manual_signal_diagnostics', fake_diagnostics)
    monkeypatch.setattr(main, 'apply_freshness_gate', lambda result, worker: result)
    response = TestClient(main.app).get('/api/manual-signal-diagnostics')
    assert response.status_code == 200
    assert observed == [False]


def test_candidate_mismatch_is_visible_and_fail_closed():
    worker = SimpleNamespace(candidate_valid=lambda: True, candidate_key='NSE_FO|64476',
                             candidate_expiry=date(2026,11,23), max_age=120)
    result = apply_freshness_gate({'expiry':'2026-11-23', 'candidate_side':'PE',
            'strike':25600, 'option_subscription':{'instrument_key':'NSE_FO|64478'},
            'quote_diagnostics':{}, 'entry':71.1, 'targets':[75.3]}, worker)
    assert result['candidate_freshness']['worker_candidate_instrument_key'] == 'NSE_FO|64476'
    assert result['candidate_freshness']['selected_instrument_key'] == 'NSE_FO|64478'
    assert not result['candidate_freshness']['candidate_identity_matches']
    assert 'CANDIDATE_IDENTITY_UNVERIFIED' in result['blockers']
    assert result['decision']=='NO_TRADE' and result['entry'] is None and not result['targets']


def test_subscription_switch_clears_prior_evidence():
    sub = OptionSubscription()
    sub.select('NSE_FO|64476')
    sub.last_depth={'instrument_key':'NSE_FO|64476','bid':10,'ask':11}
    sub.received_at=100.0
    sub.select('NSE_FO|64478')
    assert sub.last_depth is None and sub.received_at is None
    assert sub.snapshot()['depth_current_generation_matches'] is False
