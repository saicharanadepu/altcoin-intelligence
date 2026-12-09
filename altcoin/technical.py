"""Experimental technical signals; unresolved geometry is not silently approximated."""
from math import isfinite
from statistics import mean
from .unlock_strategy import Signal

SUPPORTED=("TECH_ENGULFING","TECH_PINBAR","TECH_FIB_RETRACE")
PENDING=("TECH_WAVE_PROXY","TECH_PITCHFORK","TECH_GANN_GRID")

def detect(rows, strategy, *, atr_buffer=0.25, rr=2.0):
    if strategy in PENDING:
        raise NotImplementedError(strategy+" requires verified anchor rules")
    if strategy not in SUPPORTED or atr_buffer not in (0.1,0.25,0.5) or not isfinite(rr) or rr<=0:
        raise ValueError("Invalid configuration")
    rows=list(rows)[-32:]
    if len(rows)<32:
        return None
    for r in rows:
        o,h,l,c=(r[k] for k in ("open","high","low","close"))
        if not all(isfinite(x) for x in (o,h,l,c)) or not 0<l<=min(o,c)<=max(o,c)<=h:
            raise ValueError("Invalid OHLC")
    if any(a["close_time"]>=b["close_time"] for a,b in zip(rows,rows[1:])):
        raise ValueError("Unordered candles")
    a,b=rows[-2:]; o,h,l,c=(b[k] for k in ("open","high","low","close"))
    atr=mean(max(y["high"]-y["low"],abs(y["high"]-x["close"]),abs(y["low"]-x["close"])) for x,y in list(zip(rows[:-1],rows[1:-1]))[-14:])
    if atr<=0:
        return None
    if strategy=="TECH_ENGULFING":
        buy=a["close"]<a["open"] and c>o and o<=a["close"] and c>=a["open"]
        sell=a["close"]>a["open"] and c<o and o>=a["close"] and c<=a["open"]
    elif strategy=="TECH_PINBAR":
        body=max(abs(c-o),atr*0.05)
        buy=min(o,c)-l>=2*body and h-max(o,c)<=body and c>o
        sell=h-max(o,c)>=2*body and min(o,c)-l<=body and c<o
    else:
        hist=rows[:-1]; low=min(r["low"] for r in hist); high=max(r["high"] for r in hist)
        li=next(i for i,r in enumerate(hist) if r["low"]==low)
        hi=next(i for i,r in enumerate(hist) if r["high"]==high)
        if high-low<3*atr:
            return None
        bull=high-0.618*(high-low); bear=low+0.618*(high-low)
        buy=li<hi and abs(l-bull)<=0.25*atr and c>bull and c>o
        sell=hi<li and abs(h-bear)<=0.25*atr and c<bear and c<o
    if buy==sell:
        return None
    stop=min(r["low"] for r in rows[-5:])-atr_buffer*atr if buy else max(r["high"] for r in rows[-5:])+atr_buffer*atr
    risk=c-stop if buy else stop-c
    target=c+rr*risk if buy else c-rr*risk
    if risk<=0 or risk/c>0.05 or min(stop,target)<=0:
        return None
    return Signal("BUY" if buy else "SHORT",c,stop,target,strategy)
