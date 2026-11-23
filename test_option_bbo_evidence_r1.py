import unittest
from option_bbo_evidence_r1 import compare, find_rest_contract

KEY = 'NSE_FO|64477'
def snap(key=KEY, gen=2):
    return {'instrument_key': key, 'connection': 'connected', 'connection_generation': gen,
            'depth_current_generation_matches': True, 'depth_decoded': True,
            'market_session_open_at_snapshot': True, 'websocket_receipt_age_seconds': .4,
            'observed_top_book': {'instrument_key': key, 'bid': 83.05, 'ask': 83.15}}
def rows(key=KEY):
    return [{'strike_price': 25600, 'call_options': {'instrument_key': key,
             'market_data': {'bid_price': 83.05, 'ask_price': 83.15}},
             'put_options': {'instrument_key': 'NSE_FO|OTHER', 'market_data': {}}}]

class TestEvidence(unittest.TestCase):
    def test_comparable_still_no_trade(self):
        result = compare(snap(), snap(), rows())
        self.assertTrue(result['observed'])
        self.assertFalse(result['quote_verified'])
        self.assertEqual(result['decision'], 'NO_TRADE')
        self.assertTrue(result['prices_equal_within_0_01'])
    def test_generation_changed(self):
        result = compare(snap(), snap(gen=3), rows())
        self.assertFalse(result['observed'])
        self.assertIn('CONTRACT_OR_GENERATION_CHANGED_DURING_REST_FETCH', result['reasons'])
    def test_exact_contract_required(self):
        result = compare(snap(), snap(), rows('NSE_FO|OTHER'))
        self.assertFalse(result['observed'])
    def test_duplicate_contract_rejected(self):
        self.assertIsNone(find_rest_contract(rows()+rows(), KEY))
    def test_stale_receipt_rejected(self):
        stale = snap(); stale['websocket_receipt_age_seconds'] = 15
        self.assertFalse(compare(snap(), stale, rows())['observed'])
    def test_mismatched_prices_only_observation(self):
        other = rows(); other[0]['call_options']['market_data']['ask_price'] = 90
        result = compare(snap(), snap(), other)
        self.assertTrue(result['observed'])
        self.assertFalse(result['prices_equal_within_0_01'])
        self.assertFalse(result['verified'])

if __name__ == '__main__': unittest.main()
