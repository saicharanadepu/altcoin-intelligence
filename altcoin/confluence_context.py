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
    market=context.get("market",{})
    if market.get("as_of")==stamp:
        from .market_context import detect
        oi=detect(rows,"ALT17",market,**risk)
        add("oi_reversal",oi)
        add("derivatives",oi)
        funding=market.get("funding")
        if funding is not None and abs(funding)>=0.0005:
            evidence.setdefault("funding",Evidence("BUY" if funding<0 else "SHORT",stamp))
        add("sector_rotation",detect(rows,"ALT19",market,**risk))
        dominance=market.get("btc_dominance_change")
        if dominance is not None and dominance!=0:
            evidence.setdefault("btc_dominance",Evidence("BUY" if dominance<0 else "SHORT",stamp))
        for key,name in (("relative_strength","relative_strength"),("btc_return","btc_regime")):
            value=market.get(key)
            if value is not None and value!=0:
                evidence.setdefault(name,Evidence("BUY" if value>0 else "SHORT",stamp))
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
