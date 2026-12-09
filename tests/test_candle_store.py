import pandas as pd
from altcoin.candle_store import resample

def test_resample():
    t=pd.date_range("2026-01-01",periods=6,freq="5min",tz="UTC")
    f=pd.DataFrame(dict(open_time=t,open=[10]*6,high=[12]*6,low=[9]*6,close=[11]*6,volume=[2]*6))
    cutoff=t[0]+pd.Timedelta(minutes=30)
    result=resample(f,"15M",cutoff)
    assert len(result)==2 and result.volume.tolist()==[6,6]
    assert len(resample(f.drop(index=1),"15M",cutoff))==1
    assert len(resample(f,"15M",cutoff-pd.Timedelta(seconds=1)))==1
