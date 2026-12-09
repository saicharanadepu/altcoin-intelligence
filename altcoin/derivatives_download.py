"""Binance USD-M public history; OI availability is provider-limited.
Use retrieval time as conservative availability unless independently verified.
"""
from datetime import datetime,timezone
import requests
from .context_store import Observation

BASE="https://fapi.binance.com"

def download(symbol,start,end,*,fetch=None,now=None):
    if not symbol.isalnum() or not symbol.endswith("USDT") or start.utcoffset() is None or end.utcoffset() is None or start>=end:
        raise ValueError("Invalid symbol or time range")
    observed=now or datetime.now(timezone.utc)
    if observed.utcoffset() is None or end>observed:
        raise ValueError("Invalid retrieval cutoff")
    def get(path,params):
        response=requests.get(BASE+path,params=params,timeout=20)
        response.raise_for_status()
        return response.json()
    fetch=fetch or get
    records=[]; errors={}
    for metric,path,key,value,limit in (
        ("funding","/fapi/v1/fundingRate","fundingTime","fundingRate",1000),
        ("open_interest","/futures/data/openInterestHist","timestamp","sumOpenInterest",500)):
        cursor=int(start.timestamp()*1000); stop=int(end.timestamp()*1000)
        try:
            while cursor<stop:
                params=dict(symbol=symbol,startTime=cursor,endTime=stop-1,limit=limit)
                if metric=="open_interest":
                    params["period"]="5m"
                    params["endTime"]=min(stop-1,cursor+499*300000)
                rows=fetch(path,params)
                if not isinstance(rows,list): raise ValueError("Unexpected provider response")
                stamps=[]
                for row in rows:
                    stamp=int(row[key])
                    if not cursor<=stamp<=params["endTime"] or row.get("symbol",symbol)!=symbol:
                        raise ValueError("Unexpected timestamp or symbol")
                    t=datetime.fromtimestamp(stamp/1000,timezone.utc)
                    v=float(row[value])
                    from math import isfinite
                    if not isfinite(v) or (metric=="open_interest" and v<=0): raise ValueError("Invalid metric")
                    records.append(Observation(symbol,metric,t,observed,v,BASE+path))
                    stamps.append(stamp)
                if len(stamps)!=len(set(stamps)): raise ValueError("Duplicate timestamps")
                cursor=max(stamps)+1 if len(rows)==limit else params["endTime"]+1
        except (requests.RequestException,ValueError,KeyError,TypeError) as exc:
            errors[metric]=str(exc)
    return records,errors
