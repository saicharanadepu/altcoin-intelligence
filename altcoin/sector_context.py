"""Explicit fixed baskets; no implied historical membership or missing-asset substitution."""
import pandas as pd
from .candle_store import resample

def build_sector_context(frames,sector_symbols,market_symbols):
    sector=tuple(dict.fromkeys(sector_symbols))
    market=tuple(dict.fromkeys(market_symbols))
    if len(sector)<2 or len(market)<2 or not set(sector+market)<=set(frames):
        raise ValueError("Explicit sector and market baskets with at least two assets required")
    series={}
    for symbol in set(sector+market):
        f=frames[symbol]
        series[symbol]=resample(f,"1H",f.open_time.max()+pd.Timedelta(minutes=5)).set_index("close_time").close
    def at(stamp):
        t=pd.Timestamp(stamp).floor("h")
        prev=t-pd.Timedelta(hours=1)
        returns={s:float(v[t]/v[prev]-1) for s,v in series.items() if t in v.index and prev in v.index}
        if not set(sector+market)<=returns.keys(): return {}
        return {"sector_return":sum(returns[s] for s in sector)/len(sector),"market_return":sum(returns[s] for s in market)/len(market)}
    return at
