"""Collect configured normalized JSON feeds; observation time is not historical publication proof."""
import json, sqlite3
from contextlib import closing
from datetime import datetime, timezone
from math import isfinite
from urllib.parse import urlparse
import requests
from .unlock_store import timestamp

def collect(feeds, db_path, *, fetch=None, now=None):
    observed=now or datetime.now(timezone.utc)
    if observed.utcoffset() is None: raise ValueError("Timezone required")
    def default_fetch(url):
        response=requests.get(url,timeout=15)
        response.raise_for_status()
        return response.json()
    fetch=fetch or default_fetch
    report=[]
    with closing(sqlite3.connect(db_path,timeout=30)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS unlock_observations (source TEXT, event_id TEXT, observed_at TEXT, payload TEXT, PRIMARY KEY(source,event_id,observed_at))")
        for url in feeds:
            try:
                if urlparse(url).scheme!="https": raise ValueError("HTTPS source required")
                rows=fetch(url)
                if not isinstance(rows,list): raise ValueError("Expected normalized event list")
                prepared=[]
                seen=set()
                for row in rows:
                    key=str(row["event_id"]).strip()
                    status=row["status"]
                    if not key or key in seen or status not in ("scheduled","cancelled"): raise ValueError("Invalid event identity or status")
                    seen.add(key)
                    item={"status":status}
                    if status=="scheduled":
                        symbol=row["symbol"].strip().upper()
                        qty,supply=float(row["quantity"]),float(row["circulating_supply"])
                        if not symbol.endswith("USDT") or not all(isfinite(v) and v>0 for v in (qty,supply)): raise ValueError("Invalid event values")
                        item.update(symbol=symbol,quantity=qty,circulating_supply=supply,unlock_at=timestamp(row["unlock_at"]).astimezone(timezone.utc).isoformat())
                    prepared.append((key,json.dumps(item,sort_keys=True)))
                added=0
                with db:
                    for key,payload in prepared:
                        previous=db.execute("SELECT payload,observed_at FROM unlock_observations WHERE source=? AND event_id=? ORDER BY observed_at DESC LIMIT 1",(url,key)).fetchone()
                        stamp=observed.astimezone(timezone.utc).isoformat()
                        if previous and previous[0]==payload: continue
                        if previous and previous[1]>=stamp: raise ValueError("Non-increasing observation timestamp")
                        db.execute("INSERT INTO unlock_observations VALUES (?,?,?,?)",(url,key,stamp,payload))
                        added+=1
                report.append(dict(source=url,status="ok",observed=len(rows),added=added))
            except (ValueError,TypeError,KeyError,requests.RequestException,sqlite3.Error) as exc:
                report.append(dict(source=url,status="error",reason=str(exc)))
    return report


def load_observations(db_path):
    """Convert archived observations into conservative point-in-time revisions."""
    from .unlock_store import Revision
    from .unlocks import UnlockEvent
    revisions=[]
    with closing(sqlite3.connect(db_path)) as db:
        rows=db.execute("SELECT source,event_id,observed_at,payload FROM unlock_observations ORDER BY observed_at").fetchall()
    for source,key,stamp,payload in rows:
        published=timestamp(stamp)
        item=json.loads(payload)
        event=None
        if item["status"]=="scheduled":
            event=UnlockEvent(symbol=item["symbol"],unlock_at=timestamp(item["unlock_at"]),published_at=published,quantity=item["quantity"],circulating_supply=item["circulating_supply"],source=source)
        revisions.append(Revision(json.dumps([source,key]),published,event))
    return revisions
