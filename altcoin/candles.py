"""UTC five-minute candles; never aggregate incomplete buckets."""
import pandas as pd

RULES = {"5M":"5min","15M":"15min","30M":"30min","1H":"1h","4H":"4h","6H":"6h","12H":"12h","1D":"1D"}
COLS = ["open","high","low","close","volume"]

def resample_closed(frame, timeframe, as_of):
    rule = RULES[timeframe]
    cutoff = pd.Timestamp(as_of)
    if cutoff.tzinfo is None or frame.index.tz is None:
        raise ValueError("UTC-aware timestamps required")
    d = frame[COLS].copy().sort_index()
    d.index = d.index.tz_convert("UTC")
    if d.index.has_duplicates or (d.index != d.index.floor("5min")).any():
        raise ValueError("Duplicate or misaligned candles")
    d = d.loc[d.index + pd.Timedelta(minutes=5) <= cutoff].dropna()
    g = d.resample(rule, origin="epoch", label="left", closed="left")
    out = g.agg({"open":"first","high":"max","low":"min","close":"last","volume":"sum"})
    duration = pd.Timedelta(rule)
    expected = int(duration / pd.Timedelta(minutes=5))
    return out.loc[(g.size()==expected) & (out.index+duration<=cutoff)]
