from types import SimpleNamespace
from quote_identity import assess_quote_identity
from candidate_signal_gate import apply_freshness_gate

KEY = 'NSE_FO|64489'
SUB = {'instrument_key': KEY, 'depth_decoded': False, 'exchange_bid_ask_timestamp_verified': False, 'quote_verified': False}
QUOTE = {'instrument_key': KEY, 'expiry': '2026-11-23', 'option_type': 'CE', 'strike': 25800}

def check(q=None, sub=None):
    return assess_quote_identity(QUOTE if q is None else q, SUB if sub is None else sub,
                                 expiry='2026-11-23', side='CE', strike=25800)

def test_missing_key_fails():
    assert not check({**QUOTE, 'instrument_key': None})['contract_key_matches']

def test_mismatched_key_fails():
    assert not check({**QUOTE, 'instrument_key': 'NSE_FO|other'})['contract_key_matches']

def test_matched_key_not_enough():
    r = check()
    assert r['contract_key_matches'] and not r['quote_identity_verified']

def test_wrong_expiry_fails():
    assert not check({**QUOTE, 'expiry': '2026-11-24'})['contract_metadata_matches']

def test_wrong_side_fails():
    assert not check({**QUOTE, 'option_type': 'PE'})['contract_metadata_matches']

def test_wrong_strike_fails():
    assert not check({**QUOTE, 'strike': 25900})['contract_metadata_matches']

def test_receipt_timestamp_not_proof():
    assert not check({**QUOTE, 'received_at': '2026-11-23T04:00:00Z'})['exchange_bbo_timestamp_verified']

def test_bbo_timestamp_alone_not_enough():
    assert not check({**QUOTE, 'exchange_bid_ask_timestamp_verified': True})['quote_identity_verified']

def test_full_explicit_evidence():
    s = {**SUB, 'depth_decoded': True, 'exchange_bid_ask_timestamp_verified': True, 'quote_verified': True}
    assert check({**QUOTE, 'exchange_bid_ask_timestamp_verified': True}, s)['quote_identity_verified']

def test_gate_fails_closed_even_when_candidate_fresh():
    worker = SimpleNamespace(candidate_valid=lambda: True, candidate_key=KEY,
                             candidate_expiry='2026-11-23', max_age=120)
    result = {'option_subscription': SUB, 'quote_diagnostics': QUOTE, 'expiry': '2026-11-23',
              'candidate_side': 'CE', 'strike': 25800, 'decision': 'CE', 'signal_ready': True,
              'entry': 100, 'stop_loss': 94, 'targets': [105, 110, 115]}
    out = apply_freshness_gate(result, worker)
    assert out['decision'] == 'NO_TRADE' and out['entry'] is None and not out['targets']
    assert not out['candidate_freshness']['gate_passed']
