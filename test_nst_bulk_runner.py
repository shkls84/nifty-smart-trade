import unittest
from nst_bulk_runner import run,Blocked

def state(n,job='a'):
    return dict(research_only=True,automatic_trading=False,decision='NO_TRADE',signal_ready=False,strategy_validated=False,scenario_only=True,quote_replay_eligible=False,status='COMPLETE' if n==4 else 'PAUSED',job_id=job,total_opportunities=4,processed=n)
class Tests(unittest.TestCase):
    def execute(self,call): return run(call,lambda _:None,lambda _:None)
    def test_resume(self):
        n=2
        def call(m):
            nonlocal n
            if m=='POST':n+=1
            return state(n)
        self.assertEqual(self.execute(call)['processed'],4)
    def test_lost_response(self):
        n=2
        def call(m):
            nonlocal n
            if m=='POST':
                n+=1
                if n==3:raise TimeoutError()
            return state(n)
        self.assertEqual(self.execute(call)['processed'],4)
    def test_safety(self):
        with self.assertRaises(Blocked):self.execute(lambda m:dict(state(2),automatic_trading=True))
    def test_changed_job(self):
        with self.assertRaises(Blocked):self.execute(lambda m:state(2) if m=='GET' else state(3,'b'))
    def test_retry_limit(self):
        def call(m):raise TimeoutError()
        with self.assertRaises(Blocked):self.execute(call)
    def test_complete(self):
        def call(m):
            self.assertEqual(m,'GET');return state(4)
        self.assertEqual(self.execute(call)['processed'],4)
    def test_no_progress(self):
        with self.assertRaises(Blocked):self.execute(lambda m:state(2))
if __name__=='__main__':unittest.main()
