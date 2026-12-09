"""Point-in-time local evidence. Missing external data is never fabricated."""
from . import trend_strategies, breakout_reversion, smart_money, price_action
from .combinations import Evidence
from .historical_context import structure_bias

def build(rows,context,risk):
    stamp=rows[-1]["close_time"]
    anchors=dict(context.get("anchors",{}))
    evidence=dict(context.get("evidence",{}))
    def add(name,signal):
        if signal is not None:
            anchors.setdefault(name,(signal,stamp))
            evidence.setdefault(name,Evidence(signal.side,stamp))
    add("trend",trend_strategies.detect(rows,"ALT03",**risk))
    add("breakout",trend_strategies.detect(rows,"ALT01",**risk))
    add("mean_reversion",breakout_reversion.detect(rows,"ALT08",**risk))
    add("liquidity_sweep",smart_money.detect(rows,"ALT10",**risk))
    add("smc",smart_money.detect(rows,"ALT11",**risk))
    add("price_action",price_action.detect(rows,"PA01","Retest",**risk))
    if "unlock_events" in context and context.get("symbol"):
        from .unlock_strategy import detect
        symbol=context["symbol"]
        candidates=[detect([dict(r,symbol=symbol) for r in rows],event,stamp,**risk)
                    for event in context["unlock_events"] if event.symbol==symbol and event.published_at<=stamp]
        candidates=[signal for signal in candidates if signal is not None]
        if len(candidates)==1: add("unlock",candidates[0])
    if len(rows)>=21:
        last=rows[-1]
        avg=sum(r["volume"] for r in rows[-21:-1])/20
        if avg>0 and last["volume"]>=1.5*avg and last["close"]!=last["open"]:
            evidence.setdefault("volume",Evidence("BUY" if last["close"]>last["open"] else "SHORT",stamp))
    if context.get("as_of")==stamp:
        higher=context.get("higher",{})
        for frame in higher.values():
            if len(frame) and frame.close_time.iloc[-1]<=stamp:
                bias=structure_bias(frame)
                if bias in ("Bullish","Bearish"):
                    evidence.setdefault("htf",Evidence("BUY" if bias=="Bullish" else "SHORT",stamp))
                break
    return anchors,evidence
