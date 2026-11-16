import unittest
from datetime import datetime, timedelta, timezone
from mtf_engine import build_timeframes

class MultiTimeframeTests(unittest.TestCase):
    def bars(self,n):
        base=datetime(2026,11,16,3,45,tzinfo=timezone.utc)
        return [{'timestamp':(base+timedelta(minutes=i)).isoformat(),'open':100+i,'high':102+i,'low':99+i,'close':101+i,'volume':0} for i in range(n)]
    def test_aligned_aggregations(self):
        d=build_timeframes(self.bars(45),now=datetime(2026,11,16,5,tzinfo=timezone.utc))
        self.assertEqual([len(d['timeframes'][str(p)]['candles']) for p in (1,5,15)],[45,9,3])
        self.assertEqual(d['timeframes']['15']['trend_observation'],'UPWARD')
        self.assertEqual(d['decision'],'NO_TRADE')
    def test_incomplete_excluded(self):
        d=build_timeframes(self.bars(17),now=datetime(2026,11,16,5,tzinfo=timezone.utc))
        self.assertEqual(len(d['timeframes']['15']['candles']),1)
        self.assertEqual(d['timeframes']['15']['trend_observation'],'INSUFFICIENT_DATA')
    def test_missing_minute_never_aggregated(self):
        b=self.bars(15);b.pop(4)
        d=build_timeframes(b,now=datetime(2026,11,16,5,tzinfo=timezone.utc))
        self.assertEqual(len(d['timeframes']['15']['candles']),0)
        self.assertTrue(d['quality']['session_gaps'])
    def test_forming_candle_excluded(self):
        d=build_timeframes(self.bars(15),now=datetime(2026,11,16,3,59,30,tzinfo=timezone.utc))
        self.assertEqual(len(d['timeframes']['15']['candles']),0)
    def test_no_trade(self):
        d=build_timeframes(self.bars(30),now=datetime(2026,11,16,5,tzinfo=timezone.utc))
        self.assertFalse(d['signal_enabled'])
        self.assertFalse(d['persistence_enabled'])
if __name__=='__main__':unittest.main()
