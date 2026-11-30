"""Consolidated offline evidence audit; never certifies live trading."""
from strategy35_r1 import run as integrity
from strategy32_r1 import run as backtest
from strategy34_r1 import digest
from urllib.parse import unquote
BUILD='R1-20261130-consolidated17'
def run(coverage, bulk):
    a=integrity(coverage['collection']); b=backtest(bulk)
    days=coverage['collection']['days']
    if [d['day'] for d in days]!=[d['day'] for d in b['coverage']]:raise ValueError('DATE_MISMATCH')
    for d,old in zip(days,bulk['days']):
        r=d['result']; h=digest(old.get('records',[]))
        if r.get('status')=='MATCH':
            if r.get('original_hash')!=h or r.get('fresh_hash')!=h:raise ValueError('EVENT_HASH_MISMATCH')
        elif r.get('status')=='REPEAT_MATCH':
            rr=r['days'];
            if len(rr)!=1 or rr[0]['day']!=d['day'] or rr[0]['original_hash']!=h or rr[0]['fresh_hash']!=h:raise ValueError('EVENT_HASH_MISMATCH')
        else:raise ValueError('UNMATCHED_DAY')
    missing=[]; checked=0
    for old in bulk['days']:
        day=old.get('day')
        if old.get('status')!='DAY_COMPLETE':continue
        for n in (1,5,15):
            checked+=1
            if not any(c['day']==day and c['source']=='Upstox normalized index' and c['instrument']=='NSE_INDEX|Nifty 50' and c['interval']==n and c['session_pass'] for c in a['captures']):missing.append([day,'index',n])
        contracts={i['contract'] for r in old.get('records',[]) for i in r.get('results',[]) if i.get('contract')}
        for contract in sorted(contracts):
            checked+=1
            if not any(c['day']==day and c['source']=='Upstox premium' and c['session_pass'] and unquote(c['instrument'] or '').split('/')[3:]==[contract,'minutes','1',day,day] for c in a['captures']):missing.append([day,contract,1])
    return dict(manifest_coverage=dict(checked=checked,missing=missing,complete=bool(checked) and not missing),build=BUILD,research_only=True,automatic_trading=False,decision='NO_TRADE',holdout_eligible=False,integrity=a,backtest=b,blockers=sorted(set(a['blockers']+b['blockers'])))
