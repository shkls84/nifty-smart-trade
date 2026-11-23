import unittest
from bbo_provenance_reconnect_r1 import provenance_and_reconnect


def snapshot(key='NSE_FO|64474', gen=2, fresh=True):
    return {'instrument_key': key, 'connection_generation': gen,
            'connection': 'connected', 'depth_current_generation_matches': fresh,
            'depth_decoded': fresh, 'selected_feed_liveness_verified': fresh,
            'websocket_receipt_at_utc': '2026-11-23T06:58:22+00:00' if fresh else None,
            'websocket_receipt_age_seconds': 0.2 if fresh else None,
            'observed_top_book': {'bid': 56.4, 'ask': 56.5}}


class Tests(unittest.TestCase):
    def test_stable_is_observation_not_certification(self):
        a = snapshot()
        r = provenance_and_reconnect(a, a, [], {'timing_observed': True})
        self.assertTrue(r['current_generation_fresh_ws_depth_observed'])
        self.assertFalse(r['quote_verified'])
        self.assertFalse(r['reconnect_certified'])
        self.assertEqual(r['decision'], 'NO_TRADE')

    def test_generation_change_during_fetch_is_blocked(self):
        r = provenance_and_reconnect(snapshot(gen=2), snapshot(gen=3), [], {'timing_observed': False})
        self.assertIn('CONTRACT_OR_GENERATION_CHANGED_DURING_REST_FETCH', r['blockers'])

    def test_stale_ws_not_fresh(self):
        r = provenance_and_reconnect(snapshot(), snapshot(fresh=False), [], {'timing_observed': True})
        self.assertFalse(r['current_generation_fresh_ws_depth_observed'])

    def test_rest_ltt_is_not_bbo_timestamp(self):
        rows = [{'put_options': {'instrument_key': 'NSE_FO|64474', 'market_data': {'ltt': '2026-11-23T06:58:00Z'}}}]
        r = provenance_and_reconnect(snapshot(), snapshot(), rows, {'timing_observed': True})
        self.assertIn('ltt', r['rest_timestamp_fields_observed_not_bbo_verified'])
        self.assertFalse(r['exchange_bid_ask_timestamp_verified'])

    def test_missing_key_is_blocked(self):
        r = provenance_and_reconnect(snapshot(key=None), snapshot(key=None), [], {'timing_observed': False})
        self.assertFalse(r['contract_generation_stable_during_fetch'])

    def test_no_active_reconnect_claim(self):
        r = provenance_and_reconnect(snapshot(), snapshot(), [], {'timing_observed': True})
        self.assertFalse(r['replay_certified'])
        self.assertIn('LIVE_RECONNECT_REPLAY_CERTIFICATION_PENDING', r['blockers'])

if __name__ == '__main__':
    unittest.main()
