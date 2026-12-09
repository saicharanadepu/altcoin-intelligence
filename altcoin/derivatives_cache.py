"""Persistent derivatives cache. Never backdate first-seen availability."""
import sqlite3
from contextlib import closing
from pathlib import Path
from datetime import timezone
from .context_store import Observation
from .unlock_store import timestamp

def _connect(path):
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    return sqlite3.connect(path,timeout=30)

def _schema(db):
    db.execute("""CREATE TABLE IF NOT EXISTS derivatives (
        symbol TEXT NOT NULL, metric TEXT NOT NULL, observed TEXT NOT NULL,
        published TEXT NOT NULL, value REAL NOT NULL, source TEXT NOT NULL,
        PRIMARY KEY(symbol,metric,observed,published,source))""")

def save(path,records):
    added=0
    with closing(_connect(path)) as db, db:
        _schema(db)
        for r in records:
            observed=r.observed_at.astimezone(timezone.utc).isoformat()
            published=r.published_at.astimezone(timezone.utc).isoformat()
            if published<observed: raise ValueError("Publication precedes observation")
            previous=db.execute("SELECT value,published FROM derivatives WHERE symbol=? AND metric=? AND observed=? AND source=? ORDER BY published DESC LIMIT 1",(r.symbol,r.metric,observed,r.source)).fetchone()
            if previous and previous[0]==r.value: continue
            if previous and previous[1]>=published: raise ValueError("Out-of-order revision")
            db.execute("INSERT INTO derivatives VALUES (?,?,?,?,?,?)",(r.symbol,r.metric,observed,published,r.value,r.source))
            added+=1
    return added

def load(path,symbol):
    with closing(_connect(path)) as db, db:
        _schema(db)
        rows=db.execute("SELECT symbol,metric,observed,published,value,source FROM derivatives WHERE symbol=? ORDER BY published",(symbol,)).fetchall()
    return [Observation(s,m,timestamp(o),timestamp(p),v,src) for s,m,o,p,v,src in rows]
