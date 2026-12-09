import pytest
from altcoin.market_context import detect,carry_candidate

@pytest.mark.parametrize("strategy",["ALT17","ALT18","ALT19"])
def test_missing_context(strategy):
    rows=[dict(close_time=i,open=100,high=101,low=99,close=100) for i in range(21)]
    assert detect(rows,strategy,None) is None
    assert detect(rows,strategy,{"as_of":20}) is None

def test_carry():
    assert carry_candidate(0.001,0.004) is None
    assert carry_candidate(0.002,0.004).expected_net_rate==pytest.approx(0.002)
