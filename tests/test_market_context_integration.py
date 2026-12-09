import pandas as pd
from altcoin.historical_context import build_context
from altcoin.sector_context import build_sector_context
from altcoin.execution import evaluate

def candles(mult):
    t=pd.date_range("2026-01-01",periods=48,freq="5min",tz="UTC")
    p=[100+mult*i for i in range(len(t))]
    return pd.DataFrame(dict(open_time=t,open=p,high=[x+1 for x in p],low=[x-1 for x in p],close=p,volume=100,close_time=t+pd.Timedelta(minutes=5)))

def test_market_context_no_future():
    btc,alt=candles(1),candles(2)
    sector=build_sector_context({"BTCUSDT":btc,"ALTUSDT":alt},["BTCUSDT","ALTUSDT"],["BTCUSDT","ALTUSDT"])
    at=build_context(alt,"15M",symbol="ALTUSDT",btc_frame=btc,sector_at=sector)
    early=at(pd.Timestamp("2026-01-01T01:00Z"))["market"]
    assert "btc_return" not in early
    stamp=pd.Timestamp("2026-01-01T03:00Z")
    market=at(stamp)["market"]
    assert market["as_of"]==stamp
    assert market["btc_return"]>0
    assert market["relative_strength"]>0
    assert market["sector_return"]==market["market_return"]

def test_com10_missing_context_blocks():
    result=evaluate("COM10:Basic",[{"close_time":pd.Timestamp("2026-01-01T03:00Z")}])
    assert result.status=="blocked"
