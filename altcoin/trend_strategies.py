"""Closed-candle trend signals; cross-sectional returns must be point-in-time."""
from math import isfinite
from .unlock_strategy import Signal

def detect(rows, strategy, *, peer_returns=None, atr_buffer=0.25, rr=2.0):
    if strategy not in ("ALT01","ALT02","ALT03","ALT04"):
        raise ValueError("Unsupported strategy")
    if atr_buffer not in (0.1,0.25,0.5) or not isfinite(rr) or rr<=0:
        raise ValueError("Invalid risk parameters")
    rows=list(rows)[-51:]
    if len(rows)<51:
        return None
    for r in rows:
        o,h,l,c=(r[k] for k in ("open","high","low","close"))
        if not all(isfinite(x) for x in (o,h,l,c)) or not 0<l<=min(o,c)<=max(o,c)<=h:
            raise ValueError("Invalid candle")
    if any(a["close_time"]>=b["close_time"] for a,b in zip(rows,rows[1:])):
        raise ValueError("Unordered candles")
    c=[r["close"] for r in rows]; entry=c[-1]
    if strategy=="ALT01":
        buy=entry>max(r["high"] for r in rows[-21:-1])
        sell=entry<min(r["low"] for r in rows[-21:-1])
    elif strategy=="ALT02":
        buy=entry/c[-21]-1>0.02 and c[-2]/c[-22]-1<=0.02
        sell=entry/c[-21]-1<-0.02 and c[-2]/c[-22]-1>=-0.02
    elif strategy=="ALT03":
        fast=sum(c[-20:])/20; slow=sum(c[-50:])/50
        oldfast=sum(c[-21:-1])/20; oldslow=sum(c[-51:-1])/50
        buy=fast>slow and oldfast<=oldslow
        sell=fast<slow and oldfast>=oldslow
    else:
        if peer_returns is None or len(peer_returns)<10:
            return None
        # Each peer return must cover the same 20-bar window and end time.
        peers=sorted(peer_returns)
        if not all(isfinite(x) for x in peers):
            raise ValueError("Invalid peer returns")
        ret=entry/c[-21]-1
        buy=ret>max(0,peers[int(0.8*(len(peers)-1))])
        sell=ret<min(0,peers[int(0.2*(len(peers)-1))])
    if buy==sell:
        return None
    atr=sum(max(b["high"]-b["low"],abs(b["high"]-a["close"]),abs(b["low"]-a["close"])) for a,b in list(zip(rows,rows[1:]))[-14:])/14
    stop=min(r["low"] for r in rows[-5:])-atr_buffer*atr if buy else max(r["high"] for r in rows[-5:])+atr_buffer*atr
    risk=entry-stop if buy else stop-entry
    target=entry+rr*risk if buy else entry-rr*risk
    if risk<=0 or risk/entry>0.05 or min(stop,target)<=0:
        return None
    return Signal("BUY" if buy else "SHORT",entry,stop,target,strategy+" confirmed trend signal")
