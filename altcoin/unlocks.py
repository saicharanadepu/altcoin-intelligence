from dataclasses import dataclass
from datetime import datetime, timedelta

@dataclass(frozen=True)
class UnlockEvent:
    symbol: str
    unlock_at: datetime
    published_at: datetime
    quantity: float
    circulating_supply: float
    source: str

    def __post_init__(self):
        if any(t.utcoffset() is None for t in (self.unlock_at, self.published_at)):
            raise ValueError("Timezone-aware timestamps required")
        if not self.symbol or not self.source or not (self.quantity > 0 and self.circulating_supply > 0):
            raise ValueError("Invalid unlock event")

    @property
    def supply_pct(self):
        return 100 * self.quantity / self.circulating_supply

    def phase(self, as_of: datetime):
        if as_of.utcoffset() is None:
            raise ValueError("Timezone-aware timestamp required")
        if as_of < self.published_at:
            return "unknown"
        delta = as_of - self.unlock_at
        if delta < -timedelta(days=7) or delta >= timedelta(days=7):
            return "outside"
        if delta < timedelta(0):
            return "pre"
        if delta < timedelta(days=1):
            return "unlock_24h"
        return "post"
