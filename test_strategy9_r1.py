import asyncio
from datetime import date
from unittest.mock import patch
from strategy_archive_r1 import Archive
from test_strategy8_r1 import Remote
from test_strategy_history_r1 import bars

class InventoryRemote(Remote):
    async def inventory(self,key,days):
        return {str(d) for d in days if (key,d) in self.data}

def test_inventory_and_restart():
    async def go():
        Remote.data.clear(); d=date(2026,6,15)
        async def fetch(n,day): return {'instrument_key':'a','candles':bars(day,n)}
        with patch('strategy_archive_r1.config',return_value=('url','key')),patch('strategy_archive_r1.RemoteArchive',InventoryRemote):
            for expected in (0,1):
                a=Archive(); a.start([d,d],fetch,'a','unused'); await a.task
                s=a.snapshot(); assert s['status']=='COMPLETE',s
                assert s['requested_sessions']==s['processed_sessions']==1
                assert s['archive_inventory_sessions']==s['resumed_sessions']==expected
                assert s['recovery_complete']==bool(expected) and s['decision']=='NO_TRADE'
    asyncio.run(go())
