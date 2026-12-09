"""Unified research dispatch. No orders or implicit missing-data fallbacks."""
from dataclasses import dataclass
from . import trend_strategies, breakout_reversion, smart_money, market_context
from . import technical, geometry, price_action, combinations, high_confluence

@dataclass(frozen=True)
class Outcome:
    status: str
    signal: object = None
    reason: str = ""

def evaluate(config_id, rows, *, context=None, research_opt_in=False, atr_buffer=0.25, rr=2.0):
    context=context or {}
    rows=list(rows)
    if not rows:
        return Outcome("blocked",reason="Missing candles")
    risk=dict(atr_buffer=atr_buffer,rr=rr)
    try:
        from .legacy_adapter import BASELINES,RSI_STANDALONE,CONTEXT_IDS,evaluate_base
        if config_id in CONTEXT_IDS:
            if not context.get("higher") or context.get("as_of")!=rows[-1]["close_time"]:
                return Outcome("blocked",reason="Missing closed HTF context")
            if config_id.startswith("DOW09") and context.get("peer_frame") is None:
                return Outcome("blocked",reason="Missing synchronized peer candles")
            signal=evaluate_base(config_id,rows,context)
        elif config_id in BASELINES or config_id in RSI_STANDALONE:
            signal=evaluate_base(config_id,rows)
        elif config_id.endswith(":PA") and config_id.split(":")[0] in ("SMC04","SMC07","SMC10","SMC12","SMC18"):
            from .smc_price_action import confirm
            if not research_opt_in:
                return Outcome("blocked",reason="Experimental SMC/PA mapping requires opt-in")
            base_id=config_id.split(":")[0]
            base=evaluate_base(base_id,rows)
            signal=confirm(base_id,base,rows,signal_close_time=rows[-1]["close_time"],**risk)
        elif config_id in ("ALT01","ALT02","ALT03","ALT04"):
            if config_id=="ALT04" and not context.get("peer_returns"):
                return Outcome("blocked",reason="Missing synchronized peer returns")
            signal=trend_strategies.detect(rows,config_id,peer_returns=context.get("peer_returns"),**risk)
        elif config_id in tuple(f"ALT{i:02}" for i in range(5,10)):
            signal=breakout_reversion.detect(rows,config_id,**risk)
        elif config_id in tuple(f"ALT{i:02}" for i in range(10,16)):
            signal=smart_money.detect(rows,config_id,**risk)
        elif config_id in ("ALT17","ALT18","ALT19"):
            market=context.get("market")
            required={"ALT17":("funding","oi_change"),"ALT18":("btc_return","btc_previous_return"),"ALT19":("sector_return","market_return")}[config_id]
            if not market or market.get("as_of")!=rows[-1]["close_time"] or any(market.get(k) is None for k in required):
                return Outcome("blocked",reason="Missing or stale market context")
            signal=market_context.detect(rows,config_id,market,**risk)
        elif config_id=="ALT20":
            from .unlock_strategy import detect
            if "unlock_events" not in context or not context.get("symbol"):
                return Outcome("blocked",reason="Missing historical unlock dataset")
            stamp=rows[-1]["close_time"]
            symbol=context["symbol"]
            events=[e for e in context["unlock_events"] if e.symbol==symbol and e.published_at<=stamp]
            candidates=[detect([dict(r,symbol=symbol) for r in rows],e,stamp,**risk) for e in events]
            candidates=[s for s in candidates if s is not None]
            signal=candidates[0] if len(candidates)==1 else None
        elif config_id in technical.SUPPORTED:
            signal=technical.detect(rows,config_id,**risk)
        elif config_id in technical.PENDING:
            if not research_opt_in:
                return Outcome("blocked",reason="Experimental geometry requires opt-in")
            signal=geometry.detect(rows,config_id,research_opt_in=True,**risk)
        elif config_id.startswith("PA") and ":" in config_id:
            scenario,mode=config_id.split(":")
            signal=price_action.detect(rows,scenario,mode,**risk)
        elif config_id.startswith(("COM","HC")):
            if config_id.startswith("HC") and not research_opt_in:
                return Outcome("blocked",reason="Provisional rules require opt-in")
            family=config_id.split(":")[0]
            if family in ("COM07","COM08","COM09","COM10") and ("unlock_events" not in context or not context.get("symbol")):
                return Outcome("blocked",reason="Missing historical unlock dataset")
            required_market={"COM05":("funding","oi_change"),"COM06":("sector_return","market_return","relative_strength"),"COM09":("funding","oi_change"),"COM10":("sector_return","market_return","btc_dominance_change")}
            if family in required_market:
                market=context.get("market",{})
                if market.get("as_of")!=rows[-1]["close_time"] or any(market.get(k) is None for k in required_market[family]):
                    return Outcome("blocked",reason="Missing synchronized market observations")
            if family in ("COM01","COM02","COM03","COM04","COM05","COM06","COM07","COM08","COM09","COM10","HC01","HC02"):
                from .confluence_context import build
                anchors,evidence=build(rows,context,risk)
                context=dict(context,anchors=anchors,evidence=evidence)
            elif "anchors" not in context or "evidence" not in context:
                return Outcome("blocked",reason="Missing upstream confirmations")
            args=dict(close_time=rows[-1]["close_time"])
            if config_id.startswith("HC"):
                signal=high_confluence.confirm(config_id,context["anchors"],context["evidence"],research_opt_in=True,**args)
            else:
                signal=combinations.confirm(config_id,context["anchors"],context["evidence"],**args)
        else:
            return Outcome("blocked",reason="Adapter not integrated: "+config_id)
        if signal is not None and context.get("bias_filter"):
            from .bias_gate import gate
            allowed,reason=gate(signal,rows,context.get("higher"))
            if not allowed: return Outcome("filtered",reason=reason)
        return Outcome("signal",signal) if signal is not None else Outcome("no_signal")
    except Exception as exc:
        return Outcome("error",reason=type(exc).__name__+": "+str(exc))
