"""Experimental OHLCV proxies; caller supplies contiguous closed candles."""
from math import isfinite
from statistics import mean
from .unlock_strategy import Signal
from .price_action import detect as pa_detect

def detect(rows, strategy, *, atr_buffer=0.25, rr=2.0):
    if strategy not in tuple(f"ALT{i:02}" for i in range(10,16)):
        raise ValueError("Unsupported strategy")
    if atr_buffer not in (0.1,0.25,0.5) or not isfinite(rr) or rr<=0:
        raise ValueError("Invalid risk parameters")
    rows=list(rows)[-60:]
    if len(rows)<60:
        return None
    for r in rows:
        o,h,l,c,v=(r[k] for k in ("open","high","low","close","volume"))
        if not all(isfinite(x) for x in (o,h,l,c,v)) or not 0<l<=min(o,c)<=max(o,c)<=h or v<0:
            raise ValueError("Invalid OHLCV")
    if any(a["close_time"]>=b["close_time"] for a,b in zip(rows,rows[1:])):
        raise ValueError("Unordered candles")
    if strategy=="ALT10":
        p=pa_detect(rows,"PA01","Breakout",atr_buffer=atr_buffer,rr=rr)
        return None if p is None else Signal(p.side,p.reference_entry,p.stop,p.target,"ALT10 "+p.reason)
    s=rows[-1]; entry=s["close"]; hist=rows[:-1]
    atr=mean([max(b["high"]-b["low"],abs(b["high"]-a["close"]),abs(b["low"]-a["close"])) for a,b in zip(rows[-16:-2],rows[-15:-1])])
    if atr<=0:
        return None
    hi=max(r["high"] for r in rows[-24:-4]); lo=min(r["low"] for r in rows[-24:-4])
    if strategy=="ALT11":
        a,b,c=rows[-4:-1]
        buy=b["close"]>hi and c["low"]>a["high"] and a["high"]<=s["low"]<=c["low"] and entry>c["low"]
        sell=b["close"]<lo and c["high"]<a["low"] and c["high"]<=s["high"]<=a["low"] and entry<c["high"]
    elif strategy=="ALT12":
        base=rows[-21:-1]; hi=max(r["high"] for r in base); lo=min(r["low"] for r in base)
        active=s["volume"]>1.5*mean(r["volume"] for r in base)
        buy=active and hi-lo<6*atr and s["low"]<lo<entry and entry>s["open"]
        sell=active and hi-lo<6*atr and s["high"]>hi>entry and entry<s["open"]
    elif strategy=="ALT13":
        # Approximate volume-at-price using typical-price bins, not trade-level profile.
        base=rows[-51:-1]; low=min(r["low"] for r in base); high=max(r["high"] for r in base)
        if high==low or sum(r["volume"] for r in base)<=0:
            return None
        step=(high-low)/20; bins=[0.0]*20
        for r in base:
            p=(r["high"]+r["low"]+r["close"])/3
            bins[min(19,int((p-low)/step))]+=r["volume"]
        poc=low+(max(range(20),key=lambda i:bins[i])+0.5)*step
        buy=s["low"]<poc<entry and entry>s["open"]
        sell=s["high"]>poc>entry and entry<s["open"]
    elif strategy=="ALT14":
        base=rows[-21:-1]; vol=sum(r["volume"] for r in base)
        if vol<=0:
            return None
        vwap=sum((r["high"]+r["low"]+r["close"])/3*r["volume"] for r in base)/vol
        buy=s["low"]<vwap-2*atr<entry<vwap
        sell=s["high"]>vwap+2*atr>entry>vwap
    else:
        closes=[r["close"] for r in rows]
        def rsi(i):
            d=[closes[j]-closes[j-1] for j in range(i-13,i+1)]
            g=sum(max(x,0) for x in d); l=sum(max(-x,0) for x in d)
            return 100*g/(g+l) if g+l else 50
        lows=[i for i in range(15,58) if rows[i]["low"]<min(rows[i-1]["low"],rows[i+1]["low"])]
        highs=[i for i in range(15,58) if rows[i]["high"]>max(rows[i-1]["high"],rows[i+1]["high"])]
        buy=len(lows)>=2 and lows[-1]==57 and rows[lows[-1]]["low"]<rows[lows[-2]]["low"] and rsi(lows[-1])>rsi(lows[-2]) and entry>rows[-2]["high"]
        sell=len(highs)>=2 and highs[-1]==57 and rows[highs[-1]]["high"]>rows[highs[-2]]["high"] and rsi(highs[-1])<rsi(highs[-2]) and entry<rows[-2]["low"]
    if buy==sell:
        return None
    stop=min(r["low"] for r in rows[-5:])-atr_buffer*atr if buy else max(r["high"] for r in rows[-5:])+atr_buffer*atr
    risk=entry-stop if buy else stop-entry
    target=entry+rr*risk if buy else entry-rr*risk
    if risk<=0 or risk/entry>0.05 or min(stop,target)<=0:
        return None
    return Signal("BUY" if buy else "SHORT",entry,stop,target,strategy+" confirmed experimental setup")
