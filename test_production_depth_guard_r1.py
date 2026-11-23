import unittest
from production_depth_guard_r1 import ProductionDepthGuard

class TestProductionDepthGuard(unittest.TestCase):
    def setUp(self):
        self.g = ProductionDepthGuard()
        self.assertTrue(self.g.subscribe('NSE_FO|64471', 2))

    def frame(self, **kwargs):
        args = dict(key='NSE_FO|64471', generation=2, bid=34.45, ask=34.55, receipt_monotonic=100, now_monotonic=100.1)
        args.update(kwargs)
        return self.g.observe(**args)

    def test_accepts_current_generation(self):
        self.assertTrue(self.frame())
        self.assertFalse(self.g.snapshot()['exchange_bbo_timestamp_verified'])
    def test_wrong_contract(self): self.assertFalse(self.frame(key='NSE_FO|OTHER'))
    def test_wrong_generation(self): self.assertFalse(self.frame(generation=1))
    def test_old_receipt(self): self.assertFalse(self.frame(receipt_monotonic=80))
    def test_future_receipt(self): self.assertFalse(self.frame(receipt_monotonic=101))
    def test_crossed_book(self): self.assertFalse(self.frame(bid=35))
    def test_duplicate_receipt(self):
        self.assertTrue(self.frame())
        self.assertFalse(self.frame(now_monotonic=101))
    def test_disconnect_invalidates(self):
        self.g.invalidate()
        self.assertFalse(self.frame())
    def test_resubscription_required(self):
        self.g.invalidate()
        self.assertTrue(self.g.subscribe('NSE_FO|64471', 3))
        self.assertFalse(self.frame(generation=2))
        self.assertTrue(self.frame(generation=3))
    def test_no_live_certification(self):
        self.assertFalse(self.g.snapshot()['live_reconnect_certified'])
        self.assertFalse(self.g.snapshot()['replay_certified'])

if __name__ == '__main__': unittest.main()
