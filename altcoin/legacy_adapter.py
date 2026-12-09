import pandas as pd
from math import isfinite
from .legacy.detector import detect
from .legacy.smc_strategy_registry import STRATEGIES
from .unlock_strategy import Signal
from .legacy.adaptive_smc_rsi import VARIANTS,confirmations

BASELINES=tuple(s for s in STRATEGIES if s not in ("DOW06","DOW09"))

RSI_STANDALONE=tuple(s+':'+v for s in BASELINES for v in VARIANTS if v!='RSI-HTF-v1')

CONTEXT_IDS=tuple(s+suffix for s in (*BASELINES,"DOW06","DOW09") for suffix in (("",) if s in ("DOW06","DOW09") else ()) + (":RSI-HTF-v1",) + tuple(":"+v+":LIQ" for v in VARIANTS) + (tuple(":"+v for v in VARIANTS if v!="RSI-HTF-v1") if s in ("DOW06","DOW09") else ()))

def evaluate_base(s,rows,context=None):
    context=context or {}
    config=s
    liquidity=s.endswith(':LIQ')
    if liquidity: s=s[:-4]
    s,_,variant=s.partition(':')
    if len(rows)<100: return None
    d=pd.DataFrame(rows)
    d["timestamp"]=pd.to_datetime(d.open_time,utc=True).map(lambda t:int(t.timestamp()))
    higher=context.get("higher",{})
    htf=next(iter(higher.values()),None)
    candidates=[]
    for side in (1,-1):
        out=detect(d,side,STRATEGIES[s][0],htf=htf,peer=context.get("peer_frame"))
        if "Reference entry" not in out: continue
        stamp=pd.to_datetime(out.get("Signal UTC"),utc=True,errors="coerce")
        if pd.isna(stamp) or int(stamp.timestamp())!=d.timestamp.iloc[-1]: continue
        from .historical_context import structure_bias
        aligned=bool(higher) and all(structure_bias(f)==("Bullish" if side==1 else "Bearish") for f in higher.values())
        if variant and variant not in confirmations(d,side,aligned): continue
        entry,stop,target=(float(out[k]) for k in ("Reference entry","Stop","TP2"))
        if not all(isfinite(v) and v>0 for v in (entry,stop,target)) or side*(entry-stop)<=0 or side*(target-entry)<=0: continue
        if liquidity:
            from .legacy.liquidity_exits import plan_exits
            plan=plan_exits(d,entry,side,stop,signal_close=rows[-1]["close_time"],daily=higher.get("1D"),weekly=higher.get("1W"),zones=[tuple(sorted(map(float,out[k]))) for k in ("OB zone","FVG zone") if isinstance(out.get(k),(tuple,list)) and len(out[k])==2])
            if not plan["accepted"]: continue
            stop=plan["stop"]; target=plan["targets"][1]["price"]
        candidates.append(Signal("BUY" if side==1 else "SHORT",entry,stop,target,config+" "+str(out.get("Events",out.get("Model",s)))))
    return candidates[0] if len(candidates)==1 else None
