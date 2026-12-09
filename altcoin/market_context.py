"""Experimental point-in-time market context. No live orders."""
from dataclasses import dataclass
from math import isfinite
from statistics import mean
from .unlock_strategy import Signal

@dataclass(frozen=True)
class CarryCandidate:
    long_leg: str
    short_leg: str
    expected_net_rate: float

def carry_candidate(funding_rate, round_trip_cost, expected_intervals=3):
    """Positive funding cash-and-carry only; rate persistence is an assumption."""
    if not all(isfinite(x) for x in (funding_rate,round_trip_cost,expected_intervals)) or round_trip_cost<0 or expected_intervals<=0:
        raise ValueError("Invalid carry inputs")
    net=funding_rate*expected_intervals-round_trip_cost
    return CarryCandidate("SPOT","PERPETUAL",net) if funding_rate>0 and net>0 else None

def detect(rows, strategy, context, *, atr_buffer=0.25, rr=2.0):
    if strategy not in ("ALT17","ALT18","ALT19"):
        raise ValueError("Unsupported directional strategy")
    if atr_buffer not in (0.1,0.25,0.5) or not isfinite(rr) or rr<=0:
        raise ValueError("Invalid risk parameters")
    rows=list(rows)[-21:]
    if len(rows)<21 or context is None:
        return None
    for r in rows:
        o,h,l,c=(r[k] for k in ("open","high","low","close"))
        if not all(isfinite(x) for x in (o,h,l,c)) or not 0<l<=min(o,c)<=max(o,c)<=h:
            raise ValueError("Invalid OHLC")
    if any(a["close_time"]>=b["close_time"] for a,b in zip(rows,rows[1:])):
        raise ValueError("Unordered candles")
    if context.get("as_of")!=rows[-1]["close_time"]:
        return None
    keys={"ALT17":("funding","oi_change"),"ALT18":("btc_return","btc_previous_return"),"ALT19":("sector_return","market_return")}[strategy]
    if any(context.get(k) is None for k in keys):
        return None
    a,b=(context[k] for k in keys)
    if not all(isfinite(x) for x in (a,b)):
        raise ValueError("Invalid context")
    s=rows[-1]; entry=s["close"]; ret=entry/rows[0]["close"]-1
    hi=max(r["high"] for r in rows[-6:-1]); lo=min(r["low"] for r in rows[-6:-1])
    if strategy=="ALT17":
        buy=a<=-0.0005 and b<=-0.02 and entry>hi
        sell=a>=0.0005 and b<=-0.02 and entry<lo
    elif strategy=="ALT18":
        buy=a>0.01 and b<=0.01 and ret>0 and entry>hi
        sell=a<-0.01 and b>=-0.01 and ret<0 and entry<lo
    else:
        buy=a-b>0.02 and ret>a and entry>hi
        sell=a-b<-0.02 and ret<a and entry<lo
    if buy==sell:
        return None
    atr=mean(max(y["high"]-y["low"],abs(y["high"]-x["close"]),abs(y["low"]-x["close"])) for x,y in list(zip(rows,rows[1:]))[-14:])
    stop=min(r["low"] for r in rows[-5:])-atr_buffer*atr if buy else max(r["high"] for r in rows[-5:])+atr_buffer*atr
    risk=entry-stop if buy else stop-entry
    target=entry+rr*risk if buy else entry-rr*risk
    if risk<=0 or risk/entry>0.05 or min(stop,target)<=0:
        return None
    return Signal("BUY" if buy else "SHORT",entry,stop,target,strategy+" context-confirmed breakout")
