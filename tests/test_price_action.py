import pytest
from altcoin.price_action import detect

@pytest.mark.parametrize("mode",["Early","Breakout","Retest"])
def test_sweep_buy(mode):
    rows=[dict(close_time=i,open=100,high=101,low=99,close=100) for i in range(24)]
    idx=24-{"Early":1,"Breakout":2,"Retest":3}[mode]
    rows[idx].update(low=98.8,close=100.5)
    if mode!="Early":
        rows[idx+1].update(open=100.5,high=102,close=101.5)
    if mode=="Retest":
        rows[-1].update(open=101.5,high=102,low=100.9,close=101.6)
    assert detect(rows,"PA01",mode).side=="BUY"

def test_unsupported():
    with pytest.raises(ValueError):
        detect([],"PA99","Early")

@pytest.mark.parametrize("scenario",[f"PA{i:02}" for i in range(8,13)])
@pytest.mark.parametrize("mode",["Early","Breakout","Retest"])
def test_new_configurations_accept_flat_history(scenario,mode):
    rows=[dict(close_time=i,open=100,high=101,low=99,close=100) for i in range(24)]
    assert detect(rows,scenario,mode) is None
