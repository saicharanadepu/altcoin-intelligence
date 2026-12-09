"""Research-only geometry proxies, not canonical Elliott/Gann implementations."""
from math import isfinite
from statistics import mean
from .unlock_strategy import Signal

def detect(rows, strategy, *, research_opt_in=False, atr_buffer=0.25, rr=2.0):
    if strategy not in ("TECH_WAVE_PROXY","TECH_PITCHFORK","TECH_GANN_GRID"):
        raise ValueError("Unknown geometry")
    if not research_opt_in:
        return None
    if atr_buffer not in (0.1,0.25,0.5) or not isfinite(rr) or rr<=0:
        raise ValueError("Invalid risk parameters")
    rows=list(rows)[-100:]
    if len(rows)<60:
        return None
    for r in rows:
        o,h,l,c=(r[k] for k in ("open","high","low","close"))
        if not all(isfinite(x) for x in (o,h,l,c)) or not 0<l<=min(o,c)<=max(o,c)<=h:
            raise ValueError("Invalid OHLC")
    if any(a["close_time"]>=b["close_time"] for a,b in zip(rows,rows[1:])):
        raise ValueError("Unordered candles")
    piv=[]
    for i in range(2,len(rows)-3):
        r=rows[i]; neighbors=rows[i-2:i]+rows[i+1:i+3]
        high=r["high"]>max(x["high"] for x in neighbors)
        low=r["low"]<min(x["low"] for x in neighbors)
        if high==low:
            continue
        p=(i,r["high"] if high else r["low"],1 if high else -1)
        if piv and piv[-1][2]==p[2]:
            if p[2]*(p[1]-piv[-1][1])>0:
                piv[-1]=p
        else:
            piv.append(p)
    if len(piv)<3:
        return None
    a,b,c=piv[-3:]; s=rows[-1]; entry=s["close"]; n=len(rows)-1
    atr=mean(max(y["high"]-y["low"],abs(y["high"]-x["close"]),abs(y["low"]-x["close"])) for x,y in list(zip(rows,rows[1:]))[-14:])
    if atr<=0:
        return None
    direction=-a[2]
    if strategy=="TECH_WAVE_PROXY":
        # Three-pivot impulse/pullback continuation, not a full wave count.
        if direction*(c[1]-a[1])<=0:
            return None
        level=b[1]
        valid=direction*(entry-level)>0 and direction*(rows[-2]["close"]-level)<=0
    elif strategy=="TECH_PITCHFORK":
        mx=(b[0]+c[0])/2; my=(b[1]+c[1])/2
        slope=(my-a[1])/(mx-a[0])
        level=c[1]+slope*(n-c[0])
        valid=direction*slope>0 and (s["low"]<=level<entry if direction>0 else s["high"]>=level>entry)
    else:
        # ATR-normalized 1x1 angle proxy; not chart-scale invariant canonical Gann.
        level=c[1]+direction*atr*(n-c[0])
        valid=s["low"]<=level<entry if direction>0 else s["high"]>=level>entry
    if not valid:
        return None
    stop=min(r["low"] for r in rows[-5:])-atr_buffer*atr if direction>0 else max(r["high"] for r in rows[-5:])+atr_buffer*atr
    risk=direction*(entry-stop); target=entry+direction*rr*risk
    if risk<=0 or risk/entry>0.05 or min(stop,target)<=0:
        return None
    return Signal("BUY" if direction>0 else "SHORT",entry,stop,target,strategy+" experimental geometry proxy")
