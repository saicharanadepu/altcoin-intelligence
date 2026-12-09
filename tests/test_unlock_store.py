from datetime import datetime,timezone,timedelta
from altcoin.unlock_store import Revision,known_events
from altcoin.unlocks import UnlockEvent

def test_revisions():
    t=datetime(2026,1,10,tzinfo=timezone.utc)
    e=UnlockEvent(symbol="TESTUSDT",unlock_at=t,published_at=t-timedelta(days=2),quantity=10,circulating_supply=100,source="fixture")
    revisions=[Revision("one",e.published_at,e),Revision("one",t+timedelta(days=1),None)]
    assert known_events(revisions,t-timedelta(days=3))==[]
    assert known_events(revisions,t)==[e]
    assert known_events(revisions,t+timedelta(days=2))==[]
