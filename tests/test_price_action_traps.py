import pytest
from altcoin.price_action import detect

@pytest.mark.parametrize("scenario,side,breakout,reversal",[
("PA04","SHORT",dict(open=100,high=102,low=99,close=101.5),dict(open=101.5,high=102,low=99,close=100)),
("PA05","BUY",dict(open=100,high=101,low=98,close=98.5),dict(open=98.5,high=101,low=98,close=100)),
("PA06","SHORT",dict(open=100,high=101,low=98,close=98.5),dict(open=98.5,high=99,low=98,close=98.6)),
("PA07","BUY",dict(open=100,high=102,low=99,close=101.5),dict(open=101.5,high=102,low=101,close=101.6)),
])
def test_early(scenario,side,breakout,reversal):
    rows=[dict(close_time=i,open=100,high=101,low=99,close=100) for i in range(24)]
    rows[-2].update(breakout)
    rows[-1].update(reversal)
    assert detect(rows,scenario,"Early").side==side
