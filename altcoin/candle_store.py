"""Local immutable monthly Binance archive cache; UTC, spot or USD-M."""
import io
import re
import zipfile
import hashlib
import os
from pathlib import Path
from urllib.request import urlopen
import pandas as pd

COLS=["open_time","open","high","low","close","volume","close_time","quote_volume","trades","taker_base","taker_quote","ignore"]
FRAMES={"5M":5,"15M":15,"30M":30,"1H":60,"4H":240,"6H":360,"12H":720,"1D":1440}

def validate(frame):
    frame=frame.copy()
    for key in ("open_time","close_time"):
        raw=pd.to_numeric(frame[key],errors="raise")
        if raw.empty:
            raise ValueError("Empty archive")
        unit="us" if raw.iloc[0]>=10**14 else "ms"
        frame[key]=pd.to_datetime(raw,unit=unit,utc=True)
    for key in ("open","high","low","close","volume"):
        frame[key]=pd.to_numeric(frame[key],errors="raise")
    import numpy as np
    if not np.isfinite(frame[["open","high","low","close","volume"]].to_numpy()).all():
        raise ValueError("Nonfinite candles")
    if ((frame.low<=0)|(frame.volume<0)|(frame.low>frame[["open","close"]].min(axis=1))|(frame.high<frame[["open","close"]].max(axis=1))).any():
        raise ValueError("Invalid OHLCV")
    frame=frame.sort_values("open_time")
    if frame.open_time.duplicated().any() or (frame.open_time.dt.floor("5min")!=frame.open_time).any():
        raise ValueError("Duplicate or misaligned candles")
    duration=frame.close_time-frame.open_time
    if ((duration<pd.Timedelta(minutes=5)-pd.Timedelta(milliseconds=1))|(duration>=pd.Timedelta(minutes=5))).any():
        raise ValueError("Invalid close timestamp")
    return frame[["open_time","open","high","low","close","volume","close_time"]].reset_index(drop=True)

def download_month(symbol,month,market="spot",root="data/candles"):
    if not re.fullmatch(r"[A-Z0-9]{3,30}",symbol) or not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])",month) or market not in ("spot","um"):
        raise ValueError("Invalid archive parameters")
    start=pd.Timestamp(month+"-01",tz="UTC")
    end=start+pd.offsets.MonthBegin(1)
    if end>pd.Timestamp.now(tz="UTC"):
        raise ValueError("Only completed months")
    path=Path(root)/market/symbol/(month+".parquet")
    if path.exists():
        return pd.read_parquet(path)
    prefix="spot" if market=="spot" else "futures/um"
    url=f"https://data.binance.vision/data/{prefix}/monthly/klines/{symbol}/5m/{symbol}-5m-{month}.zip"
    with urlopen(url+".CHECKSUM",timeout=30) as response:
        checksum=response.read().decode().split()[0].lower()
    with urlopen(url,timeout=60) as response:
        payload=response.read(64*1024*1024+1)
    if len(payload)>64*1024*1024 or hashlib.sha256(payload).hexdigest()!=checksum:
        raise ValueError("Archive size or checksum mismatch")
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        members=[x for x in archive.infolist() if x.filename.endswith(".csv")]
        if len(members)!=1 or members[0].file_size>128*1024*1024:
            raise ValueError("Unexpected archive contents")
        with archive.open(members[0]) as source:
            raw=pd.read_csv(source,header=None,names=COLS)
    raw=raw[raw.open_time.astype(str).str.fullmatch(r"\d+")]
    frame=validate(raw)
    if ((frame.open_time<start)|(frame.open_time>=end)).any():
        raise ValueError("Archive month mismatch")
    path.parent.mkdir(parents=True,exist_ok=True)
    import tempfile
    with tempfile.NamedTemporaryFile(dir=path.parent,suffix=".parquet",delete=False) as tmp:
        name=tmp.name
    try:
        frame.to_parquet(name,index=False)
        os.replace(name,path)
    finally:
        if os.path.exists(name): os.unlink(name)
    return frame

def resample(frame,timeframe,as_of):
    minutes=FRAMES[timeframe]
    cutoff=pd.Timestamp(as_of)
    if cutoff.tzinfo is None:
        raise ValueError("Timezone required")
    f=frame.sort_values("open_time").copy()
    if f.open_time.duplicated().any() or (f.open_time.dt.floor("5min")!=f.open_time).any():
        raise ValueError("Duplicate or misaligned candles")
    f=f[f.open_time+pd.Timedelta(minutes=5)<=cutoff].set_index("open_time")
    groups=f.resample(f"{minutes}min",origin="epoch")
    out=groups.agg({"open":"first","high":"max","low":"min","close":"last","volume":"sum"})
    out=out[groups.size()==minutes//5].dropna().reset_index()
    out["close_time"]=out.open_time+pd.Timedelta(minutes=minutes)
    return out[out.close_time<=cutoff].reset_index(drop=True)

def download_day(symbol,day,market="spot",root="data/candles"):
    if not re.fullmatch(r"[A-Z0-9]{3,30}",symbol) or market not in ("spot","um"):
        raise ValueError("Invalid archive parameters")
    start=pd.Timestamp(day,tz="UTC")
    if start.strftime("%Y-%m-%d")!=day or start+pd.Timedelta(days=1)>pd.Timestamp.now(tz="UTC"):
        raise ValueError("Only completed UTC days are supported")
    path=Path(root)/market/symbol/"daily"/(day+".parquet")
    if path.exists(): return pd.read_parquet(path)
    prefix="spot" if market=="spot" else "futures/um"
    url=f"https://data.binance.vision/data/{prefix}/daily/klines/{symbol}/5m/{symbol}-5m-{day}.zip"
    with urlopen(url+".CHECKSUM",timeout=30) as response:
        checksum=response.read().decode().split()[0].lower()
    with urlopen(url,timeout=60) as response:
        payload=response.read(8*1024*1024+1)
    if len(payload)>8*1024*1024 or hashlib.sha256(payload).hexdigest()!=checksum:
        raise ValueError("Archive size or checksum mismatch")
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        members=[x for x in archive.infolist() if x.filename.endswith(".csv")]
        if len(members)!=1 or members[0].file_size>16*1024*1024: raise ValueError("Unexpected archive")
        with archive.open(members[0]) as source:
            raw=pd.read_csv(source,header=None,names=COLS)
    frame=validate(raw[raw.open_time.astype(str).str.fullmatch(r"\d+")])
    if ((frame.open_time<start)|(frame.open_time>=start+pd.Timedelta(days=1))).any(): raise ValueError("Archive day mismatch")
    path.parent.mkdir(parents=True,exist_ok=True)
    import tempfile
    with tempfile.NamedTemporaryFile(dir=path.parent,suffix=".parquet",delete=False) as tmp: name=tmp.name
    try:
        frame.to_parquet(name,index=False)
        os.replace(name,path)
    finally:
        if os.path.exists(name): os.unlink(name)
    return frame

def load_range(symbol,start,end,market="spot",root="data/candles",on_progress=lambda done,total,label:None):
    from urllib.error import HTTPError
    lo=pd.Timestamp(start,tz="UTC"); hi=pd.Timestamp(end,tz="UTC")+pd.Timedelta(days=1)
    if hi<=lo or hi>pd.Timestamp.now(tz="UTC").floor("D"):
        raise ValueError("Choose a range ending on a completed UTC day")
    days=pd.date_range(lo,hi,inclusive="left",freq="D")
    frames=[]; monthly={}
    for i,day in enumerate(days):
        month=day.strftime("%Y-%m")
        if month not in monthly:
            if day.replace(day=1)+pd.offsets.MonthBegin(1)<=pd.Timestamp.now(tz="UTC"):
                try: monthly[month]=download_month(symbol,month,market,root)
                except HTTPError as exc:
                    if exc.code!=404: raise
                    monthly[month]=None
            else: monthly[month]=None
        f=monthly[month]
        if f is None: f=download_day(symbol,day.strftime("%Y-%m-%d"),market,root)
        frames.append(f[(f.open_time>=day)&(f.open_time<day+pd.Timedelta(days=1))])
        on_progress(i+1,len(days),day.strftime("%Y-%m-%d"))
    result=pd.concat(frames,ignore_index=True).sort_values("open_time")
    expected=pd.date_range(lo,hi,freq="5min",inclusive="left")
    if not pd.DatetimeIndex(result.open_time).equals(expected):
        raise ValueError("Missing or duplicate 5-minute candles in requested range")
    return result
