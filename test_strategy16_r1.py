from strategy_mapping_r1 import select_contracts, status, evaluate
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo

def test_selection():
    rows=[dict(instrument_type=side,expiry='2026-11-17',strike_price=s,instrument_key=f'NSE_FO|{side}{s}',lot_size=65) for side in ('CE','PE') for s in (100,150,200)]
    for side,itm in [('CE',100),('PE',200)]:
        r=select_contracts(rows,151,side,'2026-11-17'); assert r['ATM']['strike_price']==150 and r['ITM']['strike_price']==itm
    assert status()['decision']=='NO_TRADE'

def test_replay_no_future_levels():
    start=datetime(2026,11,17,9,15,tzinfo=ZoneInfo('Asia/Kolkata')); t=start+timedelta(minutes=20)
    rows=[[(start+timedelta(minutes=i)).isoformat(),100,102,98,100] for i in range(375)]
    sig=dict(timestamp=t.isoformat(),side='CE',expiry='2026-11-17'); c=dict(instrument_type='CE',expiry=sig['expiry'],lot_size=65)
    a=evaluate(sig,c,rows,fees=40,slippage=.1,min_premium=10)
    rows[20][2]=1000
    b=evaluate(sig,c,rows,fees=40,slippage=.1,min_premium=10)
    assert a['plan']==b['plan'] and a['scenario_only']
    assert evaluate(sig,c,rows,fees=40,slippage=.1,min_premium=200)['status']=='LOW_PREMIUM'
