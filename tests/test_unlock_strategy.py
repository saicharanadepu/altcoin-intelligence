from datetime import datetime,timedelta,timezone
import pytest
from altcoin.unlocks import UnlockEvent
from altcoin.unlock_strategy import detect

@pytest.mark.parametrize("side,close",[("BUY",102),("SHORT",98)])
def test_direction(side,close):
    t=datetime(2026,12,1,tzinfo=timezone.utc)
    event=UnlockEvent("TESTUSDT",t,t-timedelta(days=2),10,100,"fixture")
    rows=[dict(symbol="TESTUSDT",close_time=t-timedelta(minutes=5*(20-i)),open=100,high=101,low=99,close=100,volume=10) for i in range(21)]
    rows[-1].update(close=close,high=max(101,close),low=min(99,close),volume=20)
    signal=detect(rows,event,t)
    assert signal.side==side
    assert abs(signal.target-signal.reference_entry)==pytest.approx(2*abs(signal.stop-signal.reference_entry))
    assert detect(rows,event,t-timedelta(days=3)) is None
    rows[-1]["close_time"]=t+timedelta(minutes=5)
    with pytest.raises(ValueError):
        detect(rows,event,t)
