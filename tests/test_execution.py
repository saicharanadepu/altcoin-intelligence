from altcoin.execution import evaluate

def rows():
    return [dict(close_time=i,open=100,high=101,low=99,close=100,volume=10) for i in range(100)]

def test_blocked():
    for config in ("ALT04","ALT16","ALT17","ALT20","SMC01","COM01:Basic","HC01:Basic","TECH_GANN_GRID"):
        assert evaluate(config,rows()).status=="blocked"

def test_flat():
    assert evaluate("ALT07",rows()).status=="no_signal"
    assert evaluate("TECH_PINBAR",rows()).status=="no_signal"

def test_invalid():
    data=rows()
    data[-1]["low"]=-1
    assert evaluate("ALT07",data).status=="error"
