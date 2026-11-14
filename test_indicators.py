from indicators import ema, rsi, analyze, patterns

def test_ema_seed():
    assert ema([1, 2, 3, 4], 3) == [None, None, 2.0, 3.0]

def test_rsi_flat():
    assert rsi([100.0] * 20) == 50.0

def test_rsi_rising():
    assert rsi(list(map(float, range(20)))) == 100.0

def test_doji():
    assert 'DOJI' in patterns([{'open': 100, 'high': 105, 'low': 95, 'close': 100}])

def test_no_trade():
    assert analyze([])['decision'] == 'NO_TRADE'

def test_macd_warmup():
    assert analyze([{'open':100,'high':102,'low':99,'close':101}]*20)['macd_line'] is None

def test_macd_full():
    bars=[{'open':100+i,'high':102+i,'low':99+i,'close':101+i} for i in range(45)]
    result=analyze(bars)
    assert result['macd_line'] is not None
    assert result['macd_signal'] is not None
    assert result['decision']=='NO_TRADE'
