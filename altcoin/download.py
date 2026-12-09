"""Download public Binance candles with explicit market selection and atomic cache writes."""
import json
import re
import time
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.parse import urlencode
import pandas as pd

ENDPOINTS = {"spot":"https://api.binance.com/api/v3/klines",
             "futures":"https://fapi.binance.com/fapi/v1/klines"}
STEP = 300000

def fetch_page(url, params):
    for attempt in range(4):
        try:
            with urlopen(Request(url+"?"+urlencode(params), headers={"User-Agent":"altcoin-research/1.0"}), timeout=30) as response:
                rows = json.load(response)
            if not isinstance(rows,list):
                raise ValueError("Unexpected exchange response")
            return rows
        except OSError:
            if attempt == 3:
                raise
            time.sleep(2**attempt)

def download(symbol, market, start, end, root="data", progress=None, fetch=fetch_page):
    if not re.fullmatch(r"[A-Z0-9]+USDT",symbol):
        raise ValueError("Invalid symbol")
    url = ENDPOINTS[market]
    start,end = pd.Timestamp(start),pd.Timestamp(end)
    if start.tzinfo is None or end.tzinfo is None:
        raise ValueError("Timezone-aware range required")
    start = start.ceil("5min")
    end = min(end,pd.Timestamp.now(tz="UTC")).floor("5min")
    lo,hi = start.value//1000000,end.value//1000000
    if lo>=hi:
        raise ValueError("Empty range")
    path = Path(root)/market/symbol/(str(lo)+"_"+str(hi)+".parquet")
    if path.exists():
        return pd.read_parquet(path)
    cursor,rows = lo,[]
    while cursor<hi:
        page = fetch(url,{"symbol":symbol,"interval":"5m","startTime":cursor,"endTime":hi-1,"limit":1000})
        if not page:
            break
        times = [int(r[0]) for r in page]
        if times != sorted(set(times)) or times[0]<cursor or times[-1]>=hi or any(t%STEP for t in times):
            raise ValueError("Invalid exchange candle sequence")
        rows.extend(r[:6] for r in page)
        cursor = times[-1]+STEP
        if progress:
            progress(min(1,(cursor-lo)/(hi-lo)))
        time.sleep(0.15)
    d = pd.DataFrame(rows,columns=["timestamp","open","high","low","close","volume"])
    d.index = pd.to_datetime(d.pop("timestamp"),unit="ms",utc=True)
    d = d.astype(float)
    if len(d)!=(hi-lo)//STEP:
        raise ValueError("Incomplete historical range; not cached")
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp = path.with_suffix(".tmp")
    d.to_parquet(tmp)
    tmp.replace(path)
    return d
