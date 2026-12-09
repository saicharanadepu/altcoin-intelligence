import pytest
from altcoin.smart_money import detect

@pytest.mark.parametrize("strategy",[f"ALT{i:02}" for i in range(10,16)])
def test_no_history(strategy):
    assert detect([],strategy) is None

@pytest.mark.parametrize("strategy",[f"ALT{i:02}" for i in range(10,16)])
def test_flat(strategy):
    rows=[dict(close_time=i,open=100,high=101,low=99,close=100,volume=10) for i in range(60)]
    assert detect(rows,strategy) is None
