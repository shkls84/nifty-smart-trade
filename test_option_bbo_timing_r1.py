import unittest
from datetime import datetime, timezone, timedelta
from option_bbo_timing_r1 import timing_evidence
T=datetime(2026,11,23,6,39,6,tzinfo=timezone.utc)
def snap(t=T, key='NSE_FO|64474', gen=2):
    return {'instrument_key':key,'connection_generation':gen,'depth_current_generation_matches':True,
            'websocket_receipt_at_utc':t.isoformat()}
class TestTiming(unittest.TestCase):
    def test_observed_but_not_certified(self):
        r=timing_evidence(snap(),snap(T+timedelta(milliseconds=300)),T,T+timedelta(milliseconds=500))
        self.assertTrue(r['timing_observed']); self.assertFalse(r['exchange_timestamp_verified'])
        self.assertFalse(r['reconnect_certified']); self.assertEqual(r['ws_receipt_delta_ms'],300)
    def test_generation_switch_blocks(self):
        r=timing_evidence(snap(),snap(gen=3),T,T+timedelta(seconds=1))
        self.assertIn('CONNECTION_GENERATION_CHANGED_DURING_FETCH',r['timing_reasons'])
    def test_contract_switch_blocks(self):
        self.assertFalse(timing_evidence(snap(),snap(key='NSE_FO|OTHER'),T,T+timedelta(seconds=1))['timing_observed'])
    def test_missing_timestamp_blocks(self):
        s=snap();s['websocket_receipt_at_utc']=None
        self.assertFalse(timing_evidence(s,snap(),T,T+timedelta(seconds=1))['timing_observed'])
    def test_stale_timestamp_blocks(self):
        self.assertFalse(timing_evidence(snap(T-timedelta(seconds=20)),snap(T-timedelta(seconds=20)),T,T+timedelta(seconds=1))['timing_observed'])
    def test_backwards_receipt_blocks(self):
        self.assertFalse(timing_evidence(snap(T),snap(T-timedelta(seconds=1)),T,T+timedelta(seconds=1))['timing_observed'])
    def test_naive_timestamp_blocks(self):
        s=snap();s['websocket_receipt_at_utc']='2026-11-23T06:39:06'
        self.assertFalse(timing_evidence(s,snap(),T,T+timedelta(seconds=1))['timing_observed'])
if __name__=='__main__': unittest.main()
