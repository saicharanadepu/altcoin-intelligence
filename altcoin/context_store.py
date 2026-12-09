"""Point-in-time observations; publication and measurement times are distinct."""
import csv
from dataclasses import dataclass
from datetime import timedelta
from math import isfinite
from .unlock_store import timestamp

METRICS={"funding","open_interest","btc_return","btc_previous_return","sector_return","market_return","btc_dominance","relative_strength"}

@dataclass(frozen=True)
class Observation:
    symbol: str
    metric: str
    observed_at: object
    published_at: object
    value: float
    source: str

def load_csv(path):
    out=[]; seen=set()
    with open(path,encoding="utf-8",newline="") as f:
        for row in csv.DictReader(f):
            o=Observation(row["symbol"].strip().upper(),row["metric"],timestamp(row["observed_at"]),timestamp(row["published_at"]),float(row["value"]),row["source"].strip())
            key=(o.symbol,o.metric,o.observed_at,o.published_at)
            if not o.symbol or not o.source or o.metric not in METRICS or o.published_at<o.observed_at or not isfinite(o.value) or key in seen:
                raise ValueError("Invalid or duplicate observation")
            if o.metric=="open_interest" and o.value<=0:
                raise ValueError("Invalid open interest")
            if o.metric=="btc_dominance" and not 0<=o.value<=1:
                raise ValueError("Dominance must be a fraction")
            seen.add(key); out.append(o)
    return out

def latest(records,symbol,metric,as_of,max_age,*,observed_cutoff=None):
    if as_of.utcoffset() is None or max_age<timedelta(0):
        raise ValueError("Invalid query")
    cutoff=as_of if observed_cutoff is None else observed_cutoff
    if cutoff.utcoffset() is None or cutoff>as_of:
        raise ValueError("Invalid observation cutoff")
    candidates=[r for r in records if r.symbol==symbol and r.metric==metric and r.published_at<=as_of and cutoff-max_age<=r.observed_at<=cutoff]
    return max(candidates,key=lambda r:(r.observed_at,r.published_at),default=None)

def snapshot(records,symbol,as_of,*,sector=None,lookback=timedelta(hours=1),max_age=timedelta(minutes=15)):
    if lookback<=timedelta(0):
        raise ValueError("Positive lookback required")
    result={"as_of":as_of}
    for key,asset in (("funding",symbol),("btc_return","BTC"),("btc_previous_return","BTC"),("market_return","MARKET"),("btc_dominance","MARKET"),("relative_strength",symbol),("sector_return",sector)):
        if asset is None:
            continue
        age=timedelta(hours=8) if key=="funding" else max_age
        r=latest(records,asset,key,as_of,age)
        if r is not None:
            result[key]=r.value
    dominance=latest(records,"MARKET","btc_dominance",as_of,max_age)
    prior=latest(records,"MARKET","btc_dominance",as_of,max_age,observed_cutoff=as_of-lookback)
    if dominance and prior and dominance.observed_at>prior.observed_at:
        result["btc_dominance_change"]=dominance.value-prior.value
    current=latest(records,symbol,"open_interest",as_of,max_age)
    previous=latest(records,symbol,"open_interest",as_of,max_age,observed_cutoff=as_of-lookback)
    if current and previous and current.observed_at>previous.observed_at and previous.value>0:
        result["oi_change"]=current.value/previous.value-1
    return result
