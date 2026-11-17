import unittest
from unittest.mock import patch, AsyncMock
from history_sources import fetch_with_legacy, legacy_path

class FallbackIntervalTests(unittest.IsolatedAsyncioTestCase):
    async def test_unsupported_v2_intervals_do_not_call_api(self):
        for i in (5,15):
            with patch('history_sources.get_json', new_callable=AsyncMock) as get:
                r=await fetch_with_legacy('NSE_INDEX|Nifty 50',i,'2026-11-10',lambda _:[],{'candles':[]})
                self.assertEqual(r['fallback_status'],'NOT_SUPPORTED_FOR_INTERVAL')
                self.assertFalse(r['fallback_attempted'])
                get.assert_not_called()
    async def test_1m_fallback_still_works(self):
        with patch('history_sources.get_json', new_callable=AsyncMock, return_value={'data':{'candles':[]}}) as get:
            r=await fetch_with_legacy('NSE_INDEX|Nifty 50',1,'2026-11-10',lambda _:[],{'candles':[]})
            self.assertEqual(r['fallback_status'],'EMPTY')
            get.assert_awaited_once()
    async def test_v3_candles_do_not_trigger_fallback(self):
        with patch('history_sources.get_json', new_callable=AsyncMock) as get:
            r=await fetch_with_legacy('NSE_INDEX|Nifty 50',5,'2026-11-10',lambda _:[],{'candles':[{'close':1}]})
            self.assertEqual(len(r['candles']),1)
            get.assert_not_called()
    def test_legacy_1m_path(self):
        self.assertIn('/1minute/2026-11-10/2026-11-10',legacy_path('NSE_INDEX|Nifty 50',1,'2026-11-10'))

if __name__=='__main__': unittest.main()
