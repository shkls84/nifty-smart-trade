from main import summarize_chain

def test_empty():
    assert summarize_chain([])['contracts']==0

def test_atm_and_spread():
    rows=[{'strike_price':25000,'underlying_spot_price':25040,'call_options':{'market_data':{'bid_price':100,'ask_price':102,'volume':100,'oi':200}},'put_options':{'market_data':{'bid_price':99,'ask_price':115,'volume':0,'oi':300}}}, {'strike_price':25100,'underlying_spot_price':25040,'call_options':{'market_data':{'bid_price':60,'ask_price':62,'volume':20,'oi':100}},'put_options':{'market_data':{'bid_price':140,'ask_price':142,'volume':20,'oi':100}}}]
    result=summarize_chain(rows)
    assert result['atm_strike']==25000
    assert result['aggregate_pcr']==round(400/300,3)
    assert 'NO_VOLUME' in result['atm'][0]['put']['flags']
    assert 'WIDE_SPREAD' in result['atm'][0]['put']['flags']
