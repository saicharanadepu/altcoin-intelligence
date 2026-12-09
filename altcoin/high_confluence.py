"""Proposed rules, not verified historical definitions."""
from .combinations import LEVELS
from .unlock_strategy import Signal

FAMILIES={
"HC01":("liquidity_sweep","smc","rsi","volume"),
"HC02":("trend","price_action","volume","htf"),
"HC03":("fakeout","price_action","rsi","volume"),
"HC04":("sr_flip","price_action","volume","htf"),
"HC05":("fibonacci","price_action","rsi","htf"),
"HC06":("volatility_breakout","volume","retest","htf"),
}

def confirm(config_id, anchors, evidence, *, close_time, research_opt_in=False):
    family,level=config_id.split(":")
    if family not in FAMILIES or level not in LEVELS:
        raise ValueError("Unknown configuration")
    if not research_opt_in:
        return None
    anchor,*checks=FAMILIES[family]
    item=anchors.get(anchor)
    if item is None:
        return None
    signal,stamp=item
    if stamp!=close_time or signal.side not in ("BUY","SHORT"):
        return None
    required=checks[:1+LEVELS[level]]
    if any(k not in evidence or evidence[k].side!=signal.side or evidence[k].close_time!=close_time for k in required):
        return None
    return Signal(signal.side,signal.reference_entry,signal.stop,signal.target,config_id+" | "+signal.reason+" | "+", ".join(required))
