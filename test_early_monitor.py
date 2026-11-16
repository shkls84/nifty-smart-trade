import unittest
from early_monitor import assess

class EarlyMonitorTests(unittest.TestCase):
    def test_closed_market_blocks(self):
        result = assess({'live': False, 'bars': [], 'forming': None, 'age_seconds': None})
        self.assertEqual(result['status'], 'BLOCKED')
        self.assertEqual(result['decision'], 'NO_TRADE')
    def test_fresh_breakout_observation_only(self):
        bars = [{'start_ms': i*60000, 'high': 100, 'low': 90} for i in range(5)]
        forming = {'start_ms': 5*60000, 'open': 99, 'high': 102, 'low': 98, 'close': 101, 'tick_count': 4}
        result = assess({'live': True, 'bars': bars+[forming], 'forming': forming, 'age_seconds': 1})
        self.assertEqual(result['status'], 'OBSERVATION_ONLY')
        self.assertEqual(result['early_move_observation'], 'ABOVE_PREVIOUS_5M_HIGH')
        self.assertFalse(result['signal_enabled'])
    def test_stale_blocks(self):
        forming = {'start_ms': 5*60000, 'open': 99, 'high': 102, 'low': 98, 'close': 101, 'tick_count': 4}
        bars = [{'start_ms': i*60000, 'high': 100, 'low': 90} for i in range(5)] + [forming]
        result = assess({'live': True, 'bars': bars, 'forming': forming, 'age_seconds': 12})
        self.assertEqual(result['status'], 'BLOCKED')
