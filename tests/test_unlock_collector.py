from datetime import datetime,timezone,timedelta
from altcoin.unlock_collector import collect,load_observations
from altcoin.unlock_store import known_events

def test_observation_history(tmp_path):
    db=tmp_path/"unlock.sqlite"
    t=datetime(2026,1,1,tzinfo=timezone.utc)
    url="https://example.org/feed"
    event=dict(event_id="1",status="scheduled",symbol="TESTUSDT",quantity=10,circulating_supply=100,unlock_at=(t+timedelta(days=2)).isoformat())
    assert collect([url],db,fetch=lambda _: [event],now=t)[0]["added"]==1
    assert collect([url],db,fetch=lambda _: [event],now=t+timedelta(hours=1))[0]["added"]==0
    assert collect([url],db,fetch=lambda _: [dict(event,status="cancelled")],now=t+timedelta(days=1))[0]["added"]==1
    revisions=load_observations(db)
    assert len(known_events(revisions,t,"TESTUSDT"))==1
    assert known_events(revisions,t-timedelta(seconds=1),"TESTUSDT")==[]
    assert known_events(revisions,t+timedelta(days=1),"TESTUSDT")==[]
