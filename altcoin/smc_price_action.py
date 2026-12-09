"""Experimental combination adapter; requires an actual upstream SMC signal."""
from .price_action import detect
from .unlock_strategy import Signal

# Proposed mappings, not validated equivalence to original SMC definitions.
MAPPING={"SMC04":("PA07","PA06"),"SMC07":("PA08","PA09","PA12"),"SMC10":("PA01","PA02"),"SMC12":("PA06","PA07"),"SMC18":("PA03","PA04","PA05")}

def confirm(base_id, base_signal, candles, *, signal_close_time, mode="Retest", atr_buffer=0.25, rr=2.0):
    if base_id not in MAPPING:
        raise ValueError("Unsupported SMC combination")
    if base_signal is None:
        return None
    rows=list(candles)
    if not rows or rows[-1]["close_time"]!=signal_close_time:
        raise ValueError("SMC and PA must share the same closed candle")
    if base_signal.side not in ("BUY","SHORT"):
        raise ValueError("Invalid side")
    for scenario in MAPPING[base_id]:
        pa=detect(rows,scenario,mode,atr_buffer=atr_buffer,rr=rr)
        if pa is not None and pa.side==base_signal.side:
            return Signal(pa.side,pa.reference_entry,pa.stop,pa.target,
                          f"{base_id}:PA | {base_signal.reason} | {pa.reason}")
    return None
