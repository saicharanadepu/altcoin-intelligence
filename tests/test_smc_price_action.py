import pytest
from altcoin import smc_price_action as engine
from altcoin.unlock_strategy import Signal

def test_confirmation(monkeypatch):
    buy=Signal("BUY",100,99,102,"fixture")
    short=Signal("SHORT",100,101,98,"fixture")
    rows=[{"close_time":1}]
    monkeypatch.setattr(engine,"detect",lambda *a,**k: buy)
    assert engine.confirm("SMC10",buy,rows,signal_close_time=1).side=="BUY"
    assert engine.confirm("SMC10",short,rows,signal_close_time=1) is None
    assert engine.confirm("SMC10",None,rows,signal_close_time=1) is None
    with pytest.raises(ValueError):
        engine.confirm("SMC10",buy,rows,signal_close_time=2)
