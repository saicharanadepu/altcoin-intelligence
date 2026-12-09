"""Experimental PA01–PA07. Input must be contiguous closed OHLC candles."""
from math import isfinite
from .unlock_strategy import Signal

SUPPORTED = ("PA01", "PA02", "PA03", "PA04", "PA05", "PA06", "PA07")

def detect(rows, scenario, mode, *, atr_buffer=0.25, rr=2.0):
    if scenario not in SUPPORTED or mode not in ("Early","Breakout","Retest"):
        raise ValueError("Unsupported configuration")
    if atr_buffer not in (0.1,0.25,0.5) or not isfinite(rr) or rr<=0:
        raise ValueError("Invalid risk parameters")
    rows=list(rows)
    if len(rows)<24:
        return None
    rows=rows[-24:]
    for r in rows:
        o,h,l,c=(r[k] for k in ("open","high","low","close"))
        if not all(isfinite(x) for x in (o,h,l,c)) or not 0<l<=min(o,c)<=max(o,c)<=h:
            raise ValueError("Invalid OHLC")
    if any(a["close_time"]>=b["close_time"] for a,b in zip(rows,rows[1:])):
        raise ValueError("Unordered candles")
    lag={"Early":1,"Breakout":2,"Retest":3}[mode]
    idx=len(rows)-lag
    s=rows[idx]; hist=rows[idx-20:idx]
    hi=max(r["high"] for r in hist); lo=min(r["low"] for r in hist)
    atr=sum(max(b["high"]-b["low"],abs(b["high"]-a["close"]),abs(b["low"]-a["close"])) for a,b in list(zip(hist,hist[1:]))[-14:])/14
    if atr<=0:
        return None
    body=max(abs(s["close"]-s["open"]),atr*0.05)
    lower=min(s["open"],s["close"])-s["low"]
    upper=s["high"]-max(s["open"],s["close"])
    if scenario=="PA01":
        buy=s["low"]<lo<s["close"]
        sell=s["high"]>hi>s["close"]
    elif scenario=="PA02":
        buy=lo<=s["low"]<=lo+0.25*atr and lower>=2*body and s["close"]>s["open"]
        sell=hi-0.25*atr<=s["high"]<=hi and upper>=2*body and s["close"]<s["open"]
    elif scenario=="PA03":
        if hi-lo>5*atr:
            return None
        buy=s["open"]<lo<s["close"]
        sell=s["open"]>hi>s["close"]
    elif scenario=="PA04":
        buy=False
        sell=hist[-1]["close"]>max(r["high"] for r in hist[:-1]) and s["close"]<max(r["high"] for r in hist[:-1])
    elif scenario=="PA05":
        buy=hist[-1]["close"]<min(r["low"] for r in hist[:-1]) and s["close"]>min(r["low"] for r in hist[:-1])
        sell=False
    else:
        old=hist[:-1]; b=hist[-1]
        support=min(r["low"] for r in old); resistance=max(r["high"] for r in old)
        buy=scenario=="PA07" and b["close"]>resistance and resistance-0.25*atr<=s["low"]<=resistance+0.25*atr and s["close"]>resistance
        sell=scenario=="PA06" and b["close"]<support and support-0.25*atr<=s["high"]<=support+0.25*atr and s["close"]<support
    if buy==sell:
        return None
    level=s["high"] if buy else s["low"]
    if mode!="Early":
        b=rows[idx+1]
        if not (b["close"]>level if buy else b["close"]<level):
            return None
    if mode=="Retest":
        r=rows[-1]
        if not (r["low"]<=level<r["close"] if buy else r["high"]>=level>r["close"]):
            return None
    entry=rows[-1]["close"]
    stop=min(r["low"] for r in rows[idx:])-atr_buffer*atr if buy else max(r["high"] for r in rows[idx:])+atr_buffer*atr
    risk=(entry-stop) if buy else (stop-entry)
    target=entry+rr*risk if buy else entry-rr*risk
    if risk<=0 or risk/entry>0.05 or min(stop,target)<=0:
        return None
    return Signal("BUY" if buy else "SHORT",entry,stop,target,scenario+":"+mode)
