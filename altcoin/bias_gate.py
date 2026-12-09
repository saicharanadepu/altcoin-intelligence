"""Optional common gate. Never creates entries or overrides strategy stops."""
from .historical_context import structure_bias

def gate(signal,rows,higher):
    if signal is None: return False,"No strategy entry"
    if not higher: return False,"Missing HTF evidence"
    stamp=rows[-1]["close_time"]
    biases=[]
    for frame in higher.values():
        closed=frame.loc[frame.close_time<=stamp]
        biases.append(structure_bias(closed))
    desired="Bullish" if signal.side=="BUY" else "Bearish"
    if all(b==desired for b in biases): return True,"HTF aligned"
    if any(b=="Unavailable" for b in biases): return False,"Insufficient HTF history"
    if len(set(biases))!=1 or biases[0]!="Mixed": return False,"Opposing or conflicting HTF bias"
    if len(rows)<24: return False,"Insufficient consolidation history"
    prior=rows[-24:-3]; sweep,breakout,retest=rows[-3:]
    hi=max(r["high"] for r in prior); lo=min(r["low"] for r in prior)
    if signal.side=="BUY":
        fake=sweep["low"]<lo and lo<sweep["close"]<hi
        confirmed=breakout["close"]>hi and retest["low"]<=hi<retest["close"] and retest["close"]>retest["open"]
    else:
        fake=sweep["high"]>hi and lo<sweep["close"]<hi
        confirmed=breakout["close"]<lo and retest["high"]>=lo>retest["close"] and retest["close"]<retest["open"]
    return (True,"Range fakeout followed by opposite breakout and retest") if fake and confirmed else (False,"Consolidation: wait for confirmed move")
