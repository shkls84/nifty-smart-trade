import unittest
from datetime import datetime, timezone
from mtf_engine import build_timeframes
from main import summarize_mtf

class SummaryTests(unittest.TestCase):
    def test_compact_safety(self):
        bars=[]
        for i in range(45):
            t=datetime(2026,11,16,3,45,tzinfo=timezone.utc).timestamp()+i*60
            bars.append({'timestamp':datetime.fromtimestamp(t,timezone.utc).isoformat(),'open':25000+i,'high':25002+i,'low':24999+i,'close':25001+i,'volume':0})
        result=build_timeframes(bars,now=datetime(2026,11,16,6,0,tzinfo=timezone.utc))
        summary=summarize_mtf(result,'NSE_INDEX|Nifty 50')
        self.assertEqual(set(summary['timeframes']),{'1','5','15'})
        self.assertEqual([summary['timeframes'][p]['complete_count'] for p in ('1','5','15')],[45,9,3])
        self.assertFalse(summary['signal_enabled'])
        self.assertEqual(summary['decision'],'NO_TRADE')
        self.assertNotIn('candles',summary['timeframes']['5'])
        self.assertFalse(summary['timeframes']['15']['indicator_ready']['ema21'])

if __name__=='__main__':unittest.main()
