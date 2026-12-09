import pandas as pd
import pytest
from altcoin.download import download

def test_download_and_cache(tmp_path):
    start = pd.Timestamp("2025-01-01",tz="UTC")
    end = start+pd.Timedelta(minutes=10)
    t = start.value//1000000
    def fetch(url,params):
        return [[t,1,2,0.5,1.5,10],[t+300000,1,2,0.5,1.5,11]]
    d=download("TESTUSDT","spot",start,end,tmp_path,fetch=fetch)
    assert len(d)==2
    assert download("TESTUSDT","spot",start,end,tmp_path,fetch=lambda *a: pytest.fail("cache missed")).equals(d)

def test_missing_data(tmp_path):
    start=pd.Timestamp("2025-01-01",tz="UTC")
    with pytest.raises(ValueError,match="Incomplete"):
        download("TESTUSDT","spot",start,start+pd.Timedelta(minutes=10),tmp_path,fetch=lambda *a: [])
