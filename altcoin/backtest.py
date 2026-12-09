"""Research simulator: next-open entry, stop-first ambiguous bars, fixed notional."""
from dataclasses import dataclass,asdict
from math import isfinite
from .execution import evaluate

BATCH_LIMIT=250

@dataclass(frozen=True)
class Trade:
    side:str
    entry_time:object
    exit_time:object
    entry:float
    stop:float
    target:float
    exit:float
    reason:str
    exit_reason:str
    fees:float
    pnl:float

def run(config_id, rows, *, context_at=None, limit=BATCH_LIMIT, notional=10.0, fee=0.0005, slippage=0.0002, research_opt_in=False, atr_buffer=0.25, rr=2.0, should_stop=lambda:False, on_trade=lambda trade:None, checkpoint=None, on_checkpoint=lambda state:None):
    if not isinstance(limit,int) or not 1<=limit<=BATCH_LIMIT or not all(isfinite(x) for x in (notional,fee,slippage)) or notional<=0 or not 0<=fee<1 or not 0<=slippage<1:
        raise ValueError("Invalid simulation parameters")
    rows=list(rows)
    for r in rows:
        o,h,l,c=(r[k] for k in ("open","high","low","close"))
        if not all(isfinite(x) for x in (o,h,l,c)) or not 0<l<=min(o,c)<=max(o,c)<=h:
            raise ValueError("Invalid OHLC")
    if any(a["close_time"]>=b["close_time"] for a,b in zip(rows,rows[1:])):
        raise ValueError("Unordered candles")
    trades=[]; pending=None; position=None; counts={}; stopped=False
    from .unlock_strategy import Signal
    if checkpoint:
        trades=[Trade(**t) for t in checkpoint["trades"]]
        counts=dict(checkpoint["counts"])
        pending=Signal(**checkpoint["pending"]) if checkpoint["pending"] else None
        p=checkpoint["position"]
        position=(Signal(**p[0]),*p[1:]) if p else None
    start=checkpoint["next_index"] if checkpoint else 0
    if not isinstance(start,int) or not 0<=start<=len(rows) or len(trades)>limit:
        raise ValueError("Checkpoint incompatible with simulation range or limit")
    def save(index):
        on_checkpoint(dict(next_index=index,trades=[asdict(t) for t in trades],counts=dict(counts),pending=asdict(pending) if pending else None,position=[asdict(position[0]),*position[1:]] if position else None))
    for i in range(start,len(rows)) if len(trades)<limit else ():
        bar=rows[i]
        if should_stop():
            save(i); stopped=True; break
        o,h,l=bar["open"],bar["high"],bar["low"]
        if pending is not None:
            s=pending; pending=None; d=1 if s.side=="BUY" else -1
            entry=o*(1+d*slippage)
            if d*(entry-s.stop)>0 and d*(s.target-entry)>0:
                position=(s,d,entry,bar.get("open_time",bar["close_time"]),notional/entry)
        if position is not None:
            s,d,entry,stamp,qty=position
            stop_hit=l<=s.stop if d==1 else h>=s.stop
            target_hit=h>=s.target if d==1 else l<=s.target
            if stop_hit or target_hit:
                if stop_hit:
                    raw=min(o,s.stop) if d==1 else max(o,s.stop)
                    why="SL"
                else:
                    raw=s.target; why="TP"
                exit_price=raw*(1-d*slippage)
                fees=qty*(entry+exit_price)*fee
                pnl=d*qty*(exit_price-entry)-fees
                trades.append(Trade(s.side,stamp,bar["close_time"],entry,s.stop,s.target,exit_price,s.reason,why,fees,pnl))
                on_trade(asdict(trades[-1]))
                position=None
                if len(trades)>=limit:
                    save(i+1); break
        if position is None and i+1<len(rows):
            context=context_at(bar["close_time"]) if context_at else None
            outcome=evaluate(config_id,rows[max(0,i-499):i+1],context=context,research_opt_in=research_opt_in,atr_buffer=atr_buffer,rr=rr)
            counts[outcome.status]=counts.get(outcome.status,0)+1
            if outcome.status=="signal": pending=outcome.signal
        if i%100==0 or i==len(rows)-1 or (trades and trades[-1].exit_time==bar["close_time"]): save(i+1)
    wins=sum(t.pnl>0 for t in trades); losses=sum(t.pnl<0 for t in trades)
    equity=peak=drawdown=0.0
    for t in trades:
        equity+=t.pnl; peak=max(peak,equity); drawdown=max(drawdown,peak-equity)
    gross_win=sum(max(0,t.pnl) for t in trades); gross_loss=sum(max(0,-t.pnl) for t in trades)
    side_metrics={}
    for side in ("BUY","SHORT"):
        subset=[t for t in trades if t.side==side]
        side_metrics[side]={"completed":len(subset),"wins":sum(t.pnl>0 for t in subset),"losses":sum(t.pnl<0 for t in subset),"breakeven":sum(t.pnl==0 for t in subset),"win_rate":sum(t.pnl>0 for t in subset)/len(subset) if subset else None,"net_pnl":sum(t.pnl for t in subset)}
    return {"side_metrics":side_metrics,"trades":[asdict(t) for t in trades],"completed":len(trades),"wins":wins,"losses":losses,"breakeven":len(trades)-wins-losses,"win_rate":wins/len(trades) if trades else None,"net_pnl":equity,"max_drawdown":drawdown,"profit_factor":gross_win/gross_loss if gross_loss else None,"status":"stopped" if stopped else "complete" if len(trades)>=limit else "insufficient_sample","flag_low_win_rate":len(trades)>=BATCH_LIMIT and wins/len(trades)<0.2,"open_position":position is not None,"evaluation_counts":counts}
