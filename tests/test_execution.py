from altcoin.execution import evaluate

def rows():
    return [dict(close_time=i,open=100,high=101,low=99,close=100,volume=10) for i in range(100)]

def test_blocked():
    for config in ("ALT04","ALT16","ALT17","ALT20","SMC01:RSI-HTF-v1","COM05:Basic","HC01:Basic","TECH_GANN_GRID"):
        outcome=evaluate(config,rows())
        assert outcome.status=="blocked", (config,outcome.reason)

def test_flat():
    assert evaluate("ALT07",rows()).status=="no_signal"
    assert evaluate("TECH_PINBAR",rows()).status=="no_signal"

def test_invalid():
    data=rows()
    data[-1]["low"]=-1
    assert evaluate("ALT07",data).status=="error"


def test_legacy_baseline_dispatch(monkeypatch):
    from altcoin import legacy_adapter
    monkeypatch.setattr(legacy_adapter,"evaluate_base",lambda *args: None)
    assert evaluate("SMC01",rows()).status=="no_signal"


def test_local_combination_dispatch():
    assert evaluate("COM01:Basic",rows()).status in ("no_signal","signal")
