from types import SimpleNamespace
from datetime import date
import pytest
from candidate_signal_gate import apply_freshness_gate

@pytest.mark.parametrize('fresh,key,expiry,quote_key,blocker', [
(False,'NSE_FO|1','2026-11-23','NSE_FO|1','CANDIDATE_FRESHNESS_UNVERIFIED'),
(True,'NSE_FO|2','2026-11-23','NSE_FO|2','CANDIDATE_IDENTITY_UNVERIFIED'),
(True,'NSE_FO|1','2026-11-24','NSE_FO|1','CANDIDATE_IDENTITY_UNVERIFIED'),
(True,'NSE_FO|1','2026-11-23',None,'OPTION_QUOTE_CONTRACT_KEY_UNVERIFIED'),
(True,'NSE_FO|1','2026-11-23','NSE_FO|2','OPTION_QUOTE_CONTRACT_KEY_UNVERIFIED')])
def test_block(fresh,key,expiry,quote_key,blocker):
    worker=SimpleNamespace(candidate_valid=lambda:fresh,candidate_key='NSE_FO|1',candidate_expiry=date(2026,11,23),max_age=120)
    result=apply_freshness_gate(dict(expiry=expiry,option_subscription={'instrument_key':key},quote_diagnostics={'instrument_key':quote_key},entry=100,stop_loss=94,targets=[106],blockers=['EXISTING']),worker)
    assert result['decision']=='NO_TRADE' and result['entry'] is None and result['stop_loss'] is None and not result['targets']
    assert blocker in result['blockers'] and 'EXISTING' in result['blockers']

def test_pass_does_not_authorize():
    worker=SimpleNamespace(candidate_valid=lambda:True,candidate_key='NSE_FO|1',candidate_expiry=date(2026,11,23),max_age=120)
    result=apply_freshness_gate(dict(expiry='2026-11-23',option_subscription={'instrument_key':'NSE_FO|1'},quote_diagnostics={'instrument_key':'NSE_FO|1'},decision='NO_TRADE',blockers=['EXISTING']),worker)
    assert result['candidate_freshness']['candidate_fresh'] is True
    assert result['candidate_freshness']['candidate_identity_matches'] is True
    assert result['candidate_freshness']['gate_passed'] is False  # quote provenance is not certified
    assert result['decision']=='NO_TRADE' and 'EXISTING' in result['blockers']
    assert 'EXCHANGE_QUOTE_TIMESTAMP_UNVERIFIED' in result['blockers']
