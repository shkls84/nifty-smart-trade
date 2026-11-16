import unittest
from datetime import datetime, timedelta, timezone
from intelligence import inspect

class IntelligenceTests(unittest.TestCase):
    def bars(self, count=60):
        start=datetime(2026,11,16,3,45,tzinfo=timezone.utc)
        return [{'timestamp':(start+timedelta(minutes=i)).isoformat(),'open':100+i*.1,'high':101+i*.1,'low':99+i*.1,'close':100.5+i*.1,'volume':0} for i in range(count)]
    def test_research_safety(self):
        d=inspect(self.bars(),now=datetime(2026,11,16,5,0,tzinfo=timezone.utc));self.assertEqual(d['decision'],'NO_TRADE');self.assertFalse(d['signal_enabled'])
    def test_opening_range(self):
        d=inspect(self.bars(),now=datetime(2026,11,16,5,0,tzinfo=timezone.utc));self.assertIsNotNone(d['levels']['opening_range_15m'])
    def test_no_fake_vwap(self):
        d=inspect(self.bars(),now=datetime(2026,11,16,5,0,tzinfo=timezone.utc));self.assertIsNone(d['levels']['vwap'])
    def test_insufficient(self):
        d=inspect([],now=datetime(2026,11,16,5,0,tzinfo=timezone.utc));self.assertEqual(d['status'],'BLOCKED')
    def test_no_fake_futures(self):
        d=inspect(self.bars(),now=datetime(2026,11,16,5,0,tzinfo=timezone.utc));self.assertEqual(d['futures_volume_status'],'NOT_CONNECTED')
if __name__=='__main__':unittest.main()
