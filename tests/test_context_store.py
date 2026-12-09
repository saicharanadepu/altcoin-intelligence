from datetime import datetime,timezone,timedelta
from altcoin.context_store import Observation,latest,snapshot

def test_point_in_time():
    t=datetime(2026,1,1,12,tzinfo=timezone.utc)
    records=[Observation("X","open_interest",t-timedelta(hours=1),t-timedelta(hours=1),100,"fixture"),Observation("X","open_interest",t,t,90,"fixture"),Observation("X","funding",t,t+timedelta(minutes=1),0.001,"fixture")]
    assert latest(records,"X","funding",t,timedelta(hours=8)) is None
    assert abs(snapshot(records,"X",t)["oi_change"]+0.1)<1e-9
    assert "oi_change" not in snapshot(records,"X",t+timedelta(minutes=30))
