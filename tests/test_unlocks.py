from datetime import datetime, timedelta, timezone
from altcoin.unlocks import UnlockEvent

def test_point_in_time():
    t = datetime(2026, 12, 1, tzinfo=timezone.utc)
    e = UnlockEvent("TESTUSDT", t, t-timedelta(days=3), 10, 100, "fixture")
    assert e.supply_pct == 10
    assert e.phase(t-timedelta(days=4)) == "unknown"
    assert e.phase(t-timedelta(days=1)) == "pre"
    assert e.phase(t) == "unlock_24h"
    assert e.phase(t+timedelta(days=2)) == "post"
    assert e.phase(t+timedelta(days=7)) == "outside"
