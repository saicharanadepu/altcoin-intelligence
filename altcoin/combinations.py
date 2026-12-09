"""Confluence adapter; upstream evidence must be computed point-in-time."""
from dataclasses import dataclass
from .unlock_strategy import Signal

@dataclass(frozen=True)
class Evidence:
    side: str
    close_time: object

# Anchor, mandatory confirmations, additional confirmations in order.
FAMILIES={
 "COM01":("trend",("price_action",),("volume","htf")),
 "COM02":("breakout",("volume",),("retest","htf")),
 "COM03":("smc",("price_action","rsi"),("volume","htf")),
 "COM04":("mean_reversion",("liquidity_sweep",),("rsi","volume")),
 "COM05":("oi_reversal",("funding","price_action"),("volume","htf")),
 "COM06":("sector_rotation",("relative_strength",),("volume","btc_regime")),
 "COM07":("unlock",("price_action",),("volume","htf")),
 "COM08":("unlock",("smc",),("price_action","volume")),
 "COM09":("unlock",("derivatives",),("price_action","volume")),
 "COM10":("unlock",("sector_rotation","btc_dominance"),("relative_strength","volume")),
}
LEVELS={"Basic":0,"Balanced":1,"Strong":2}

def confirm(config_id, anchors, evidence, *, close_time):
    family,level=config_id.split(":")
    if family not in FAMILIES or level not in LEVELS:
        raise ValueError("Unsupported combination")
    anchor,required,extra=FAMILIES[family]
    item=anchors.get(anchor)
    if item is None:
        return None
    signal,stamp=item
    if stamp!=close_time or signal.side not in ("BUY","SHORT"):
        return None
    checks=required+extra[:LEVELS[level]]
    for name in checks:
        value=evidence.get(name)
        if value is None or value.close_time!=close_time or value.side!=signal.side:
            return None
    return Signal(signal.side,signal.reference_entry,signal.stop,signal.target,
                  config_id+" | "+signal.reason+" | "+", ".join(checks))
