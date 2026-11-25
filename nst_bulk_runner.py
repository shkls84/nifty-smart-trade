"""Local, authenticated NST research runner. No order execution."""
import argparse
import getpass
import json
import time
import urllib.request
import urllib.parse
import urllib.error

URL = 'https://nifty-smart-trade.onrender.com/api/strategy-bulk-r1'
PARAMS = {'fees':50,'slippage':1,'min_premium':20}

class Blocked(Exception): pass

def request(method, token):
    req=urllib.request.Request(URL+'?'+urllib.parse.urlencode(PARAMS),method=method,headers={'x-nst-bulk-token':token,'Accept':'application/json'},data=b'' if method=='POST' else None)
    with urllib.request.urlopen(req,timeout=180) as response:
        return json.load(response)

def validate(r):
    for key,value in {'research_only':True,'automatic_trading':False,'decision':'NO_TRADE','signal_ready':False,'strategy_validated':False,'scenario_only':True,'quote_replay_eligible':False}.items():
        if (r.get(key) is not value) if isinstance(value,bool) else (r.get(key)!=value):
            raise Blocked('Safety flag mismatch: '+key)
    if r.get('status') not in ('PAUSED','COMPLETE'):
        raise Blocked('Server status: '+str(r.get('status')))
    n,total=r.get('processed'),r.get('total_opportunities')
    if type(n) is not int or type(total) is not int or not 0<=n<=total or not r.get('job_id') or (r['status']=='COMPLETE')!=(n==total):
        raise Blocked('Invalid checkpoint')
    return r

def run(call, pause=time.sleep, report=print, max_failures=5):
    baseline=None; failures=0; previous=-1
    while True:
        try:
            r=validate(call('GET'))
            identity=(r['job_id'],r['total_opportunities'])
            if baseline is None: baseline=identity
            if identity!=baseline or r['processed']<previous: raise Blocked('Checkpoint changed or regressed')
            previous=r['processed']
            report(f"Processed {previous}/{identity[1]}")
            if r['status']=='COMPLETE': return r
            result=call('POST')
            if result.get('status') in ('BUSY','RETRY_REQUIRED','PREMIUM_READBACK_REQUIRED'):
                raise OSError('Temporary server status: '+result['status'])
            result=validate(result)
            if (result['job_id'],result['total_opportunities'])!=baseline or result['processed']!=previous+1:
                raise Blocked('Unexpected advancement; stop and inspect')
            previous=result['processed']; failures=0
            pause(2)
        except (OSError,TimeoutError,json.JSONDecodeError) as exc:
            failures+=1
            if failures>=max_failures: raise Blocked('Retry limit reached; restart runner to resume') from exc
            report(f'Temporary failure; checking checkpoint again ({failures}/{max_failures})')
            pause(min(60,2**failures*5))

def main():
    token=getpass.getpass('NST_BULK_TOKEN (hidden): ')
    if not token: raise SystemExit('Token required')
    try:
        result=run(lambda method:request(method,token))
        with open('NST_bulk_report.json','w',encoding='utf-8') as f: json.dump(result,f,indent=2)
        print('Complete. Research report: NST_bulk_report.json')
    except (Blocked,KeyboardInterrupt) as exc:
        print('Stopped. Saved server checkpoint remains available. '+str(exc))
        raise SystemExit(1)

if __name__=='__main__': main()
