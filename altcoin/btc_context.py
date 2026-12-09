"""Exact closed-hour BTC returns and aligned altcoin relative strength."""
import pandas as pd
from .candle_store import resample

def build_btc_context(btc,alt):
    def hourly(frame):
        cutoff=frame.open_time.max()+pd.Timedelta(minutes=5)
        return resample(frame,"1H",cutoff).set_index("close_time").close
    b=hourly(btc)
    a=hourly(alt)
    def at(stamp):
        t=pd.Timestamp(stamp).floor("h")
        prev=t-pd.Timedelta(hours=1)
        older=t-pd.Timedelta(hours=2)
        if not all(x in b.index for x in (t,prev,older)): return {}
        current=float(b[t]/b[prev]-1)
        result={"btc_return":current,"btc_previous_return":float(b[prev]/b[older]-1)}
        if t in a.index and prev in a.index:
            result["relative_strength"]=float(a[t]/a[prev]-1)-current
        return result
    return at
