import unittest
from datetime import datetime, timezone, timedelta
from option_bbo_timing_r1 import timing_evidence
from bbo_provenance_reconnect_r1 import provenance_and_reconnect

T = datetime(2026, 11, 23, 14, 19, 18, tzinfo=timezone.utc)

def snap(key='NSE_FO|64471', generation=2):
    return {'instrument_key': key, 'connection_generation': generation,
            'websocket_receipt_at_utc': T.isoformat(),
            'depth_current_generation_matches': True,
            'connection': 'connected', 'depth_decoded': True,
            'selected_feed_liveness_verified': True,
            'websocket_receipt_age_seconds': 0.1}

class TestPreciseBlockers(unittest.TestCase):
    def test_missing_contract_not_called_change(self):
        a = snap(None, 0)
        r = provenance_and_reconnect(a, a, [], {'timing_observed': False})
        self.assertIn('CONTRACT_UNAVAILABLE_DURING_REST_FETCH', r['blockers'])
        self.assertNotIn('CONTRACT_CHANGED_DURING_REST_FETCH', r['blockers'])
        self.assertIn('CONNECTION_GENERATION_UNAVAILABLE', r['blockers'])
        self.assertFalse(r['quote_verified'])
    def test_real_contract_change(self):
        r = provenance_and_reconnect(snap('A'), snap('B'), [], {'timing_observed': False})
        self.assertIn('CONTRACT_CHANGED_DURING_REST_FETCH', r['blockers'])
    def test_real_generation_change(self):
        r = provenance_and_reconnect(snap(generation=2), snap(generation=3), [], {'timing_observed': False})
        self.assertIn('CONNECTION_GENERATION_CHANGED_DURING_REST_FETCH', r['blockers'])
    def test_stable_contract_does_not_trigger_change(self):
        r = provenance_and_reconnect(snap(), snap(), [], {'timing_observed': True})
        self.assertNotIn('CONTRACT_CHANGED_DURING_REST_FETCH', r['blockers'])
        self.assertNotIn('CONNECTION_GENERATION_CHANGED_DURING_REST_FETCH', r['blockers'])
        self.assertFalse(r['reconnect_certified'])
    def test_timing_missing_contract(self):
        a = snap(None, 0)
        r = timing_evidence(a, a, T, T + timedelta(milliseconds=10))
        self.assertIn('CONTRACT_UNAVAILABLE', r['timing_reasons'])
        self.assertNotIn('CONTRACT_CHANGED_DURING_FETCH', r['timing_reasons'])
    def test_timing_real_change(self):
        r = timing_evidence(snap('A'), snap('B'), T, T + timedelta(milliseconds=10))
        self.assertIn('CONTRACT_CHANGED_DURING_FETCH', r['timing_reasons'])
    def test_no_certification(self):
        a = snap()
        r = provenance_and_reconnect(a, a, [], {'timing_observed': True})
        self.assertEqual(r['decision'], 'NO_TRADE')
        self.assertFalse(r['exchange_bid_ask_timestamp_verified'])
        self.assertFalse(r['replay_certified'])

if __name__ == '__main__': unittest.main()
