import pandas as pd
from .smc_strategy_registry import strategy_id, STRATEGIES
from .smc_advanced import advanced
MODELS=tuple(name for name,status in STRATEGIES.values() if status=='implemented')
def detect(d,side,model='Strict',htf=None,peer=None):
    if model not in MODELS: raise ValueError('Unknown entry model')
    sid=strategy_id(model)
    if sid.startswith("DOW"):
        from .dow_theory import detect_dow
        return detect_dow(d,side,sid,model,htf,peer)
    if int(sid[3:])>=8: return advanced(d,side,sid,model)
    # Transform bearish prices so the same causal rules apply in both directions.
    q=d.copy()
    if side==-1:
        q["high"]=-d.low; q["low"]=-d.high; q["close"]=-d.close; q["open"]=-d.open
    h,l,c,o=q.high,q.low,q.close,q.open
    atr=pd.concat([h-l,(h-c.shift()).abs(),(l-c.shift()).abs()],axis=1).max(axis=1).rolling(14).mean()
    rv=q.volume/q.volume.shift().rolling(20).median()
    adaptive=rv.shift(1).rolling(60,min_periods=20).quantile(.65).clip(1.0,2.0)
    state=None; events=[]
    for i in range(25,len(q)):
        if state and (i-state["start"]>80 or l.iloc[i]<state["extreme"]):
            state=None
        if state is None:
            if model=="Continuation":
                ceiling=h.iloc[i-20:i].max()
                if c.iloc[i]>ceiling and c.iloc[i]-o.iloc[i]>.7*atr.iloc[i] and c.iloc[i]>c.iloc[i-20:i].mean() and c.iloc[i-1]>c.iloc[i-20]:
                    state={"start":i,"swept":ceiling,"extreme":l.iloc[i-10:i].min(),"level":ceiling,"stage":"BOS","bos_i":i,"bos_level":ceiling,"events":[("Continuation BOS",i)]}
                continue
            floor=l.iloc[i-20:i].min()
            if l.iloc[i]<floor and c.iloc[i]>floor:
                state={"start":i,"swept":floor,"extreme":l.iloc[i],"level":h.iloc[i-10:i].max(),"stage":"SWEEP","events":[("Sweep",i)]}
            continue
        stage=state["stage"]
        if stage=="SWEEP" and c.iloc[i]>state["level"] and c.iloc[i]-o.iloc[i]>.7*atr.iloc[i]:
            state.update(stage="CHOCH",break_i=i,impulse=h.iloc[i],pullback=False)
            state["events"].append(("CHoCH proxy",i))
            if model=="Early reversal":
                state.update(stage="RETEST",entry_i=i,entry=c.iloc[i],stop=state["extreme"]-.2*atr.iloc[i])
                state["events"].append(("Early reversal",i))
        elif stage=="CHOCH":
            if c.iloc[i]<o.iloc[i]: state["pullback"]=True
            if state["pullback"] and c.iloc[i]>state["impulse"] and c.iloc[i]-o.iloc[i]>.7*atr.iloc[i]:
                state.update(stage="BOS",bos_i=i,bos_level=state["impulse"])
                state["events"].append(("BOS proxy",i))
                if l.iloc[i]>h.iloc[i-2]:
                    state["fvg"]=(h.iloc[i-2],l.iloc[i])
                opposite=[j for j in range(max(state["break_i"],i-10),i) if c.iloc[j]<o.iloc[j]]
                if opposite:
                    j=opposite[-1]; state["ob"]=(l.iloc[j],h.iloc[j])
                if model=="Momentum" and rv.iloc[i]>=adaptive.iloc[i]:
                    state.update(stage="RETEST",entry_i=i,entry=c.iloc[i],stop=state["extreme"]-.2*atr.iloc[i])
                    state["events"].append(("Momentum",i))
        elif stage=="BOS":
            zones=[state[k] for k in ("ob","fvg") if k in state]
            if zones and c.iloc[i]<min(z[0] for z in zones):
                state=None; continue
            if model!="Strict" and "fvg" not in state and l.iloc[i]>h.iloc[i-2]:
                state["fvg"]=(h.iloc[i-2],l.iloc[i])
                state["fvg_created"]=i
            rejected={k for k in ("ob","fvg") if k in state and i>state.get(k+"_created",state["bos_i"]) and l.iloc[i]<=state[k][1] and h.iloc[i]>=state[k][0] and c.iloc[i]>state[k][1] and c.iloc[i]>o.iloc[i]}
            if model=="Sequential retest":
                seen=state.setdefault("rejected",set())
                for k in ("ob","fvg"):
                    if k in state and c.iloc[i]<state[k][0]: seen.discard(k)
                seen.update(rejected)
            valid=(model=="Strict" and len(zones)==2 and all(l.iloc[i]<=z[1] and h.iloc[i]>=z[0] and c.iloc[i]>z[1] for z in zones) and c.iloc[i]>o.iloc[i] and rv.iloc[i]>=1.2) or (model=="FVG retest" and "fvg" in rejected) or (model=="OB retest" and "ob" in rejected) or (model=="Sequential retest" and state.get("rejected")=={"ob","fvg"} and bool(rejected) and rv.iloc[i]>=1.2)
            if model=="Continuation":
                level=state["bos_level"]
                valid=l.iloc[i]<=level and c.iloc[i]>level and c.iloc[i]>o.iloc[i] and rv.iloc[i]>=adaptive.iloc[i]
            if valid:
                state.update(stage="RETEST",entry_i=i,entry=c.iloc[i],stop=state["extreme"]-.2*atr.iloc[i])
                state["events"].append(("OB + FVG rejection" if model=="Strict" else model,i))
        elif stage=="RETEST":
            if i-state["entry_i"]>4 or l.iloc[i]<=state["stop"] or h.iloc[i]>=state["entry"]+2*(state["entry"]-state["stop"]): state=None
    if not state: return {"Direction":"Long" if side==1 else "Short","Stage":"WAIT"}
    out={"Direction":"Long" if side==1 else "Short","Stage":state["stage"],"Sweep price":side*state["extreme"],"Events":", ".join(x[0] for x in state["events"])}
    out["Model"]=model
    out["Strategy ID"]=strategy_id(model)
    out["Strategy version"]="2.0"
    out["Adaptive RVOL threshold"]=round(float(adaptive.iloc[-1]),2) if pd.notna(adaptive.iloc[-1]) else None
    out["Swept level"]=side*state["swept"]
    out["Invalidation"]=side*state["extreme"]
    out["Sweep UTC"]=pd.to_datetime(q.timestamp.iloc[state["start"]],unit="s",utc=True)
    out["Last event UTC"]=pd.to_datetime(q.timestamp.iloc[state["events"][-1][1]],unit="s",utc=True)
    out["Age (candles)"]=len(q)-1-state["events"][-1][1]
    out["Latest RVOL"]=round(float(rv.iloc[-1]),2) if pd.notna(rv.iloc[-1]) else None
    if "break_i" in state: out["CHoCH level"]=side*state["level"]
    if "bos_level" in state: out["BOS level"]=side*state["bos_level"]
    for key in ("ob","fvg"):
        if key in state:
            lo,hi=sorted(side*x for x in state[key])
            out[key.upper()+" zone"]=f"{lo:,.2f} – {hi:,.2f}"
    if state["stage"]=="RETEST":
        out["Retest RVOL"]=round(float(rv.iloc[state["entry_i"]]),2)
        entry=state["entry"]; risk=entry-state["stop"]
        if risk>0:
            out.update({"Reference entry":side*entry,"Stop":side*state["stop"],"TP1":side*(entry+risk),"TP2":side*(entry+2*risk),"TP3":side*(entry+3*risk),"Signal UTC":str(pd.to_datetime(q.timestamp.iloc[state["entry_i"]],unit="s",utc=True))})
    return out

