import pytest
from strategy_combined_r1 import select,evidence_report,risk_scenario,risk_status

def test_combined():
    f=dict(breakout=True,ema=True,rsi=True,macd=True); p=dict(engulfing=True,atr_strict=True)
    assert select(1,'bullish',f,p)['regime_combined']
    assert select(-1,'bearish',f,p)['engulfing_ema_pe']
    assert not any(select(1,'sideways',f,p).values())
    assert not any(select(-1,'bullish',f,p).values())
    assert not any(select(1,'bullish',f,dict(engulfing=False,atr_strict=True)).values())
def test_evidence():
    r=evidence_report([(3,2,True,True),(3,-1,True,False),(1,2,False,True),(0,-1,False,False)])
    assert r['major_move']['precision']==r['major_move']['recall']==.5
    assert r['score_buckets']['3']['observed_hit_rate']==.5
    assert not r['confidence_calibrated'] and not r['major_move_validated']
def test_risk():
    r=risk_scenario(100,110,10,5,1)
    assert r['net_scenario_pnl']==85 and r['stop_levels']['8']==92
    assert not r['validated'] and not risk_status()['targets_validated']
    with pytest.raises(ValueError): risk_scenario(0,110,10,5)
    with pytest.raises(ValueError): risk_scenario(float('nan'),110,10,5)
