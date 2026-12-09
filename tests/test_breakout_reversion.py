import pytest
from altcoin.breakout_reversion import detect

def rows():
    return [dict(close_time=i,open=100,high=101,low=99,close=100) for i in range(52)]

@pytest.mark.parametrize("strategy",[f"ALT{i:02}" for i in range(5,10)])
def test_flat(strategy):
    assert detect(rows(),strategy) is None

@pytest.mark.parametrize("side",["BUY","SHORT"])
def test_retest(side):
    data=rows()
    if side=="BUY":
        data[-2].update(high=102,close=101.5)
        data[-1].update(open=101.5,high=102,low=101,close=101.6)
    else:
        data[-2].update(low=98,close=98.5)
        data[-1].update(open=98.5,high=99,low=98,close=98.4)
    assert detect(data,"ALT07").side==side
