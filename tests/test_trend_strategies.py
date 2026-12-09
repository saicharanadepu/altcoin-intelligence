import pytest
from altcoin.trend_strategies import detect

def rows():
    return [dict(close_time=i,open=100,high=101,low=99,close=100) for i in range(51)]

@pytest.mark.parametrize("close,side",[(102,"BUY"),(98,"SHORT")])
def test_donchian(close,side):
    data=rows()
    data[-1].update(close=close,high=max(101,close),low=min(99,close))
    assert detect(data,"ALT01").side==side

@pytest.mark.parametrize("strategy",["ALT01","ALT02","ALT03","ALT04"])
def test_flat(strategy):
    assert detect(rows(),strategy,peer_returns=[0]*10) is None
