"""Experimental ALT20 signal; closed candles only, no order execution."""
from dataclasses import dataclass
from math import isfinite
from .unlocks import UnlockEvent

@dataclass(frozen=True)
class Signal:
    side: str
    reference_entry: float
    stop: float
    target: float
    reason: str

def detect(candles, event: UnlockEvent, as_of, *, min_unlock_pct=1.0, rvol=1.2, atr_buffer=0.25, rr=2.0):
    """Rows: symbol, close_time (aware datetime), open, high, low, close, volume.
    Caller supplies point-in-time event and completed candles. Entry is a reference,
    not a fill; simulator must execute no earlier than next candle.
    """
    if not all(isfinite(x) and x>0 for x in (min_unlock_pct,rvol,rr)) or atr_buffer not in (0.1,0.25,0.5):
        raise ValueError("Invalid parameters")
    phase=event.phase(as_of)
    if phase in ("unknown","outside") or event.supply_pct<min_unlock_pct:
        return None
    rows=list(candles)
    if len(rows)<21:
        return None
    if any(r["symbol"]!=event.symbol or r["close_time"].utcoffset() is None or r["close_time"]>as_of for r in rows):
        raise ValueError("Wrong symbol or unclosed candle")
    if any(a["close_time"]>=b["close_time"] for a,b in zip(rows,rows[1:])):
        raise ValueError("Unordered candles")
    rows=rows[-21:]
    for r in rows:
        o,h,l,c,v=(r[k] for k in ("open","high","low","close","volume"))
        if not all(isfinite(x) for x in (o,h,l,c,v)) or l<=0 or v<0 or not l<=min(o,c)<=max(o,c)<=h:
            raise ValueError("Invalid candle")
    last=rows[-1]; prev=rows[:-1]
    base=sum(r["volume"] for r in prev)/20
    if base<=0 or last["volume"]<rvol*base:
        return None
    atr=sum(max(b["high"]-b["low"],abs(b["high"]-a["close"]),abs(b["low"]-a["close"])) for a,b in list(zip(rows,rows[1:]))[-14:])/14
    hi=max(r["high"] for r in prev); lo=min(r["low"] for r in prev)
    entry=last["close"]
    if entry>hi and entry>last["open"]:
        side="BUY"; stop=min(r["low"] for r in rows[-5:])-atr_buffer*atr
        target=entry+rr*(entry-stop)
    elif entry<lo and entry<last["open"]:
        side="SHORT"; stop=max(r["high"] for r in rows[-5:])+atr_buffer*atr
        target=entry-rr*(stop-entry)
    else:
        return None
    if min(stop,target)<=0 or abs(entry-stop)/entry>0.05 or entry==stop:
        return None
    return Signal(side,entry,stop,target,f"{phase}: confirmed range breakout with relative volume; unlock {event.supply_pct:.2f}%")
