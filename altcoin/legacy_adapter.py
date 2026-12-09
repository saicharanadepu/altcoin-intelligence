import pandas as pd
from math import isfinite
from .legacy.detector import detect
from .legacy.smc_strategy_registry import STRATEGIES
from .unlock_strategy import Signal

BASELINES=tuple(s for s in STRATEGIES if s not in ("DOW06","DOW09"))

def evaluate_base(s,rows):
    if len(rows)<100: return None
    d=pd.DataFrame(rows)
    d["timestamp"]=pd.to_datetime(d.open_time,utc=True).map(lambda t:int(t.timestamp()))
    candidates=[]
    for side in (1,-1):
        out=detect(d,side,STRATEGIES[s][0])
        if "Reference entry" not in out: continue
        stamp=pd.to_datetime(out.get("Signal UTC"),utc=True,errors="coerce")
        if pd.isna(stamp) or int(stamp.timestamp())!=d.timestamp.iloc[-1]: continue
        entry,stop,target=(float(out[k]) for k in ("Reference entry","Stop","TP2"))
        if not all(isfinite(v) and v>0 for v in (entry,stop,target)) or side*(entry-stop)<=0 or side*(target-entry)<=0: continue
        candidates.append(Signal("BUY" if side==1 else "SHORT",entry,stop,target,s+" "+str(out.get("Events",out.get("Model",s)))))
    return candidates[0] if len(candidates)==1 else None
