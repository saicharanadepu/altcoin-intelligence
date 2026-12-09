import pandas as pd
from altcoin.candles import resample_closed

def test_complete_buckets_only():
    idx = pd.date_range("2026-01-01", periods=6, freq="5min", tz="UTC")
    d = pd.DataFrame({k: range(1,7) for k in ["open","high","low","close","volume"]},index=idx)
    out = resample_closed(d,"15M",idx[4])
    assert len(out)==1
    assert out.iloc[0].volume==6
    assert out.iloc[0].close==3
    assert resample_closed(d.drop(idx[1]),"15M",idx[4]).empty
