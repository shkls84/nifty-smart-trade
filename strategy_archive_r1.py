"""Opt-in background index research, never an execution signal."""
import asyncio, json, sqlite3, os
from datetime import datetime, timezone
from contextlib import closing
from strategy_history_r1 import collect
from mtf_warmup import build_warmup
from strategy_comparison_r1 import compare
from strategy_durable_r1 import RemoteArchive, config
BUILD='R1-20261124-strategy10'

def db(path):
    c=sqlite3.connect(path,timeout=5)
    c.execute('CREATE TABLE IF NOT EXISTS strategy_sessions (instrument TEXT, day TEXT, payload TEXT NOT NULL, PRIMARY KEY(instrument,day))')
    return c

def load(path,key,day):
    with closing(db(path)) as c:
        r=c.execute('SELECT payload FROM strategy_sessions WHERE instrument=? AND day=?',(key,str(day))).fetchone()
        return json.loads(r[0]) if r else None

def save(path,key,day,rows):
    with closing(db(path)) as c, c:
        c.execute('INSERT OR REPLACE INTO strategy_sessions VALUES (?,?,?)',(key,str(day),json.dumps(rows,allow_nan=False)))

class Archive:
    def __init__(self):
        self.task=None; self.state={'status':'IDLE'}
    def snapshot(self):
        return {**self.state,'strategy_build':BUILD,'research_only':True,'automatic_trading':False,'decision':'NO_TRADE','signal_ready':False,'strategy_validated':False}
    def start(self,days,fetch,key,path):
        if self.task and not self.task.done(): return self.snapshot()
        days=sorted(set(days))
        self.state={'status':'RUNNING','requested_sessions':len(days),'accepted_sessions':0,'fetch_failures':[],'storage_path_configured':bool(os.getenv('NST_STRATEGY_DB_PATH'))}
        settings=config()
        self.remote=RemoteArchive(settings) if settings else None
        self.state.update(storage_backend='supabase' if self.remote else 'sqlite', durable_readback_sessions=0, resumed_sessions=0, storage_error=None, archive_inventory_sessions=None, archive_inventory_verified=False, processed_sessions=0, recovery_complete=False)
        self.task=asyncio.create_task(self.run(days,fetch,key,path)); return self.snapshot()
    async def stop(self):
        if self.task and not self.task.done():
            self.task.cancel()
            try: await self.task
            except asyncio.CancelledError: pass
    async def run(self,days,fetch,key,path):
        one=[]; five=[]; fifteen=[]; now=datetime.now(timezone.utc)
        try:
            if self.remote and hasattr(self.remote, 'inventory'):
                inventory=await self.remote.inventory(key,days)
                self.state.update(archive_inventory_sessions=len(inventory),archive_inventory_verified=True)
            for day in sorted(set(days)):
                cached=await self.remote.load(key,day) if self.remote else await asyncio.to_thread(load,path,key,day)
                for attempt in range(3):
                    rows={}
                    async def read(n,d):
                        if cached is not None: p={'candles':cached[str(n)]}
                        else:
                            p=await fetch(n,d)
                            if p.get('instrument_key')!=key: raise ValueError('Instrument mismatch')
                        rows[str(n)]=p['candles']; return p
                    result=await collect([day],read,now)
                    if result['accepted_sessions']:
                        if self.remote:
                            if cached is None: await self.remote.save(key,day,rows)
                            self.state['durable_readback_sessions']+=1
                        elif cached is None: await asyncio.to_thread(save,path,key,day,rows)
                        if cached is not None: self.state['resumed_sessions']+=1
                        one.append(rows['1']); five.extend(rows['5']); fifteen.extend(rows['15']); self.state['accepted_sessions']=len(one); break
                    cached=None
                    if attempt<2: await asyncio.sleep(2*(attempt+1))
                else: self.state['fetch_failures'].append(str(day))
                self.state['processed_sessions']+=1
                await asyncio.sleep(.25)
            def evaluate():
                mtf=build_warmup(one,five,fifteen,now=now); r=compare(mtf)
                r['sample_target_met']=len(one)>=60 and not self.state['fetch_failures'] and r['historical_source_reconciled'] and all(r[p]['baseline']['observations']>0 for p in ('development','holdout'))
                return r
            self.state['comparison_result']=await asyncio.to_thread(evaluate)
            self.state['recovery_complete']=bool(self.remote and self.state['archive_inventory_verified'] and self.state['resumed_sessions']==self.state['archive_inventory_sessions']==len(days) and len(one)==len(days))
            self.state['status']='COMPLETE' if not self.state['fetch_failures'] else 'PARTIAL'
        except asyncio.CancelledError:
            self.state['status']='CANCELLED'; raise
        except Exception as exc:
            self.state.update(status='FAILED',error_type=type(exc).__name__,storage_error='ARCHIVE_OR_EVALUATION_ERROR')
archive=Archive()
