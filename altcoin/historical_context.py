from .candle_store import FRAMES,resample
import pandas as pd

def build_context(frame,tf):
    cutoff=frame.open_time.max()+pd.Timedelta(minutes=5)
    higher={k:resample(frame,k,cutoff) for k,v in FRAMES.items() if v>FRAMES[tf]}
    daily=resample(frame,"1D",cutoff)
    weekly=daily.set_index("open_time").resample("W-MON",label="left",closed="left")
    w=weekly.agg({"open":"first","high":"max","low":"min","close":"last","volume":"sum"})
    w=w[weekly.size()==7].dropna().reset_index()
    w["close_time"]=w.open_time+pd.Timedelta(days=7)
    higher["1W"]=w
    def at(stamp):
        closed={k:d.iloc[:d.close_time.searchsorted(stamp,side="right")].tail(500) for k,d in higher.items()}
        return {"higher":closed,"timeframe":tf,"as_of":stamp}
    return at

def structure_bias(d):
    if len(d)<20: return "Unavailable"
    h=list(d.high); l=list(d.low)
    highs=[h[i] for i in range(2,len(h)-2) if h[i]>max(h[i-2:i]+h[i+1:i+3])]
    lows=[l[i] for i in range(2,len(l)-2) if l[i]<min(l[i-2:i]+l[i+1:i+3])]
    if min(len(highs),len(lows))<2:return "Unavailable"
    if highs[-1]>highs[-2] and lows[-1]>lows[-2]:return "Bullish"
    if highs[-1]<highs[-2] and lows[-1]<lows[-2]:return "Bearish"
    return "Mixed"
