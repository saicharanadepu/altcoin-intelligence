from datetime import datetime,timezone,timedelta
from altcoin.context_store import Observation,latest
from altcoin.derivatives_cache import save,load

def test_first_seen(tmp_path):
    t=datetime(2026,1,1,tzinfo=timezone.utc)
    path=tmp_path/"metrics.sqlite"
    def record(hours,value):
        return Observation("TESTUSDT","funding",t,t+timedelta(hours=hours),value,"test")
    assert save(path,[record(1,.001)])==1
    assert save(path,[record(2,.001)])==0
    assert save(path,[record(3,.002)])==1
    rows=load(path,"TESTUSDT")
    assert len(rows)==2
    assert latest(rows,"TESTUSDT","funding",t,timedelta(days=1)) is None
    assert latest(rows,"TESTUSDT","funding",t+timedelta(hours=2),timedelta(days=1)).value==.001
    assert latest(rows,"TESTUSDT","funding",t+timedelta(hours=3),timedelta(days=1)).value==.002
