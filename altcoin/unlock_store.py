"""Historical unlock schedules. Publication timestamps must be independently sourced."""
import csv
from dataclasses import dataclass
from datetime import datetime, timedelta
from math import isfinite
from .unlocks import UnlockEvent

@dataclass(frozen=True)
class Revision:
    event_id: str
    published_at: datetime
    event: UnlockEvent | None

def timestamp(value):
    result=datetime.fromisoformat(value.replace("Z","+00:00"))
    if result.utcoffset() is None:
        raise ValueError("Timezone required")
    return result

def load_csv(path):
    revisions=[]
    seen=set()
    with open(path,encoding="utf-8",newline="") as source:
        for row in csv.DictReader(source):
            key=row["event_id"].strip()
            published=timestamp(row["published_at"])
            if not key or not row["source"].strip() or (key,published) in seen:
                raise ValueError("Missing provenance or duplicate revision")
            seen.add((key,published))
            status=row["status"].strip().lower()
            if status not in ("scheduled","cancelled"):
                raise ValueError("Unknown status")
            event=None
            if status=="scheduled":
                qty=float(row["quantity"]); supply=float(row["circulating_supply"])
                if not all(isfinite(x) and x>0 for x in (qty,supply)):
                    raise ValueError("Invalid quantities")
                symbol=row["symbol"].strip().upper()
                if not symbol:
                    raise ValueError("Missing symbol")
                event=UnlockEvent(symbol=symbol,unlock_at=timestamp(row["unlock_at"]),published_at=published,quantity=qty,circulating_supply=supply,source=row["source"])
            revisions.append(Revision(key,published,event))
    return sorted(revisions,key=lambda r:r.published_at)

def known_events(revisions,as_of,symbol=None,window_days=7):
    if as_of.utcoffset() is None or window_days<0:
        raise ValueError("Invalid query")
    latest={}
    for r in sorted(revisions,key=lambda r:r.published_at):
        if r.published_at<=as_of:
            latest[r.event_id]=r.event
    delta=timedelta(days=window_days)
    return sorted([e for e in latest.values() if e is not None and (symbol is None or e.symbol==symbol) and abs(e.unlock_at-as_of)<=delta],key=lambda e:e.unlock_at)
