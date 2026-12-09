"""Closed candle breakout and mean reversion signals."""
from math import isfinite
from statistics import mean, pstdev
from .unlock_strategy import Signal

def detect(rows, strategy, *, atr_buffer=0.25, rr=2.0):
    if strategy not in ("ALT05","ALT06","ALT07","ALT08","ALT09"):
        raise ValueError("Unsupported strategy")
    if atr_buffer not in (0.1,0.25,0.5) or not isfinite(rr) or rr<=0:
        raise ValueError("Invalid risk parameters")
    rows=list(rows)[-52:]
    if len(rows)<52:
        return None
    for r in rows:
        o,h,l,c=(r[k] for k in ("open","high","low","close"))
        if not all(isfinite(x) for x in (o,h,l,c)) or not 0<l<=min(o,c)<=max(o,c)<=h:
            raise ValueError("Invalid OHLC")
    if any(a["close_time"]>=b["close_time"] for a,b in zip(rows,rows[1:])):
        raise ValueError("Unordered candles")
    c=[r["close"] for r in rows]; s=rows[-1]; entry=c[-1]
    tr=[max(b["high"]-b["low"],abs(b["high"]-a["close"]),abs(b["low"]-a["close"])) for a,b in zip(rows,rows[1:])]
    atr=mean(tr[-15:-1])
    if atr<=0:
        return None
    if strategy=="ALT05":
        base=rows[-6:-1]
        tight=mean(tr[-6:-1])<=0.65*mean(tr[-26:-6])
        expanded=tr[-1]>=1.5*atr
        buy=tight and expanded and entry>max(r["high"] for r in base)
        sell=tight and expanded and entry<min(r["low"] for r in base)
    elif strategy=="ALT06":
        fast=mean(c[-21:-1]); slow=mean(c[-51:-1])
        buy=fast>slow and s["low"]<=fast<entry and entry>s["open"]
        sell=fast<slow and s["high"]>=fast>entry and entry<s["open"]
    elif strategy=="ALT07":
        base=rows[-22:-2]; hi=max(r["high"] for r in base); lo=min(r["low"] for r in base)
        buy=c[-2]>hi and abs(s["low"]-hi)<=0.25*atr and entry>hi
        sell=c[-2]<lo and abs(s["high"]-lo)<=0.25*atr and entry<lo
    else:
        window=40 if strategy=="ALT08" else 20
        history=c[-window-1:-1]; avg=mean(history); sd=pstdev(history)
        if sd<=0:
            return None
        lower=avg-2*sd; upper=avg+2*sd
        if strategy=="ALT08":
            buy=c[-2]<lower<entry<avg
            sell=c[-2]>upper>entry>avg
        else:
            buy=s["low"]<lower<entry and entry>s["open"]
            sell=s["high"]>upper>entry and entry<s["open"]
    if buy==sell:
        return None
    stop=min(r["low"] for r in rows[-5:])-atr_buffer*atr if buy else max(r["high"] for r in rows[-5:])+atr_buffer*atr
    risk=entry-stop if buy else stop-entry
    target=entry+rr*risk if buy else entry-rr*risk
    if risk<=0 or risk/entry>0.05 or min(stop,target)<=0:
        return None
    return Signal("BUY" if buy else "SHORT",entry,stop,target,strategy+" confirmed breakout/reversion")
