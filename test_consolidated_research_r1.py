from datetime import datetime,timedelta
from strategy23_r1 import features
from strategy_premium_r1 import IST
from strategy_mapping_r1 import evaluate

def test_gap_atr_flat_intrabar():
    t=datetime(2026,11,16,9,15,tzinfo=IST)
    bars=[(t+timedelta(minutes=i),(100+i,100+i,100+i,100+i)) for i in range(40)]
    assert features(bars)['atr']

def test_zero_volatility_is_skip():
    t=datetime(2026,11,16,9,15,tzinfo=IST)
    rows=[[(t+timedelta(minutes=i)).isoformat(),100,100,100,100] for i in range(375)]
    r=evaluate(dict(timestamp=(t+timedelta(minutes=40)).isoformat(),side='CE',expiry='2026-11-17'),dict(instrument_type='CE',expiry='2026-11-17',lot_size=65),rows,fees=50,slippage=1,min_premium=20)
    assert r['status']=='ZERO_VOLATILITY'
