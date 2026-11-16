import unittest
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from candle_quality import audit_candles
from early_monitor import assess_verified_history

IST = ZoneInfo('Asia/Kolkata')

class VerifiedEarlyMonitorTests(unittest.TestCase):
    def make_report(self, now, n=30):
        start = now - timedelta(minutes=n+1)
        start = start.replace(second=0, microsecond=0)
        candles = []
        for i in range(n):
            ts = start + timedelta(minutes=i)
            candles.append({'timestamp':ts.isoformat(),'open':100,'high':101,'low':99,'close':100,'volume':0})
        return audit_candles(candles,1,now=now)

    def test_valid_history_observation_only(self):
        now=datetime(2026,11,16,10,30,tzinfo=IST).astimezone(timezone.utc)
        r=assess_verified_history(self.make_report(now),{'live':True,'age_seconds':1},now)
        self.assertEqual(r['status'],'OBSERVATION_ONLY')
        self.assertEqual(r['closed_count'],30)
        self.assertFalse(r['signal_enabled'])
        self.assertEqual(r['decision'],'NO_TRADE')
        self.assertEqual(r['metrics']['basis'],'six_closed_exchange_api_1m_candles')

    def test_insufficient_history_blocked(self):
        now=datetime(2026,11,16,10,30,tzinfo=IST).astimezone(timezone.utc)
        r=assess_verified_history(self.make_report(now,5),{'live':True,'age_seconds':1},now)
        self.assertEqual(r['status'],'BLOCKED')

    def test_stale_feed_blocked(self):
        now=datetime(2026,11,16,10,30,tzinfo=IST).astimezone(timezone.utc)
        r=assess_verified_history(self.make_report(now),{'live':True,'age_seconds':9},now)
        self.assertIn('TICK_STALE_OR_UNKNOWN',r['blocking_reasons'])

    def test_outside_session_blocked(self):
        now=datetime(2026,11,16,17,30,tzinfo=IST).astimezone(timezone.utc)
        r=assess_verified_history(self.make_report(now),{'live':True,'age_seconds':1},now)
        self.assertIn('OUTSIDE_NSE_SESSION',r['blocking_reasons'])

    def test_gap_blocks(self):
        now=datetime(2026,11,16,10,30,tzinfo=IST).astimezone(timezone.utc)
        report=self.make_report(now)
        report['session_gaps']=[{'missing_bars':1}]
        r=assess_verified_history(report,{'live':True,'age_seconds':1},now)
        self.assertIn('SESSION_GAPS',r['blocking_reasons'])

if __name__=='__main__':unittest.main()
