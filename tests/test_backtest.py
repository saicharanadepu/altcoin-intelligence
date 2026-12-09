from altcoin import backtest
from altcoin.execution import Outcome
from altcoin.unlock_strategy import Signal

def test_stop_first(monkeypatch):
    monkeypatch.setattr(backtest,"evaluate",lambda *a,**k:Outcome("signal",Signal("BUY",100,98,104,"fixture")))
    rows=[dict(close_time=1,open=100,high=101,low=99,close=100),dict(close_time=2,open=101,high=105,low=97,close=102)]
    result=backtest.run("fixture",rows,fee=0,slippage=0)
    assert result["completed"]==1
    assert result["trades"][0]["entry"]==101
    assert result["trades"][0]["exit_reason"]=="SL"
    assert result["status"]=="insufficient_sample"
    assert not result["flag_low_win_rate"]
