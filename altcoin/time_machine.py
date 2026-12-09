"""Historical replay: never reveal future candles or exit outcomes before their time."""
from datetime import datetime

def replay(rows, trade, cursor):
    visible=[dict(r) for r in rows if r["close_time"]<=cursor]
    entry_time=trade["entry_time"]
    exit_time=trade.get("exit_time")
    entered=cursor>=entry_time
    exited=exit_time is not None and cursor>=exit_time
    details={}
    if entered:
        details={k:trade[k] for k in ("side","entry","stop","target","reason","entry_time") if k in trade}
    if exited:
        details.update({k:trade[k] for k in ("exit","exit_time","exit_reason","fees","pnl") if k in trade})
    return {"candles":visible,"trade":details,"status":"closed" if exited else "open" if entered else "before_entry"}
