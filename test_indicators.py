from backend.indicators import ema, rsi, analyze, patterns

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
