import pytest
from altcoin.geometry import detect

@pytest.mark.parametrize("strategy",["TECH_WAVE_PROXY","TECH_PITCHFORK","TECH_GANN_GRID"])
def test_geometry(strategy):
    rows=[dict(close_time=i,open=100,high=101,low=99,close=100) for i in range(100)]
    assert detect(rows,strategy) is None
    assert detect(rows,strategy,research_opt_in=True) is None
