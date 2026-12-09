from .candle_store import FRAMES,resample
import pandas as pd

def build_context(frame,tf,*,symbol=None,unlock_revisions=None,market_records=None,sector=None,btc_frame=None,sector_at=None):
    if unlock_revisions is not None and not symbol:
        raise ValueError('Unlock history requires an exact symbol')
    revisions=tuple(unlock_revisions) if unlock_revisions is not None else None
    if market_records is not None and not symbol:
        raise ValueError("Market history requires an exact symbol")
    records=tuple(market_records) if market_records is not None else None
    btc_at=None
    if btc_frame is not None:
        from .btc_context import build_btc_context
        btc_at=build_btc_context(btc_frame,frame)
    cutoff=frame.open_time.max()+pd.Timedelta(minutes=5)
    higher={k:resample(frame,k,cutoff) for k,v in FRAMES.items() if v>FRAMES[tf]}
    daily=resample(frame,"1D",cutoff)
    weekly=daily.set_index("open_time").resample("W-MON",label="left",closed="left")
    w=weekly.agg({"open":"first","high":"max","low":"min","close":"last","volume":"sum"})
    w=w[weekly.size()==7].dropna().reset_index()
    w["close_time"]=w.open_time+pd.Timedelta(days=7)
    higher["1W"]=w
    def at(stamp):
        closed={k:d.iloc[:d.close_time.searchsorted(stamp,side="right")].tail(500) for k,d in higher.items()}
        context={"higher":closed,"timeframe":tf,"as_of":stamp}
        if revisions is not None:
            from .unlock_store import known_events
            context.update(symbol=symbol,unlock_events=known_events(revisions,stamp,symbol))
        if records is not None:
            from .context_store import snapshot
            context["market"]=snapshot(records,symbol,stamp,sector=sector)
        if btc_at is not None:
            context.setdefault("market",{"as_of":stamp}).update(btc_at(stamp))
        if sector_at is not None:
            context.setdefault("market",{"as_of":stamp}).update(sector_at(stamp))
        return context
    return at

def structure_bias(d):
    if len(d)<20: return "Unavailable"
    h=list(d.high); l=list(d.low)
    highs=[h[i] for i in range(2,len(h)-2) if h[i]>max(h[i-2:i]+h[i+1:i+3])]
    lows=[l[i] for i in range(2,len(l)-2) if l[i]<min(l[i-2:i]+l[i+1:i+3])]
    if min(len(highs),len(lows))<2:return "Unavailable"
    if highs[-1]>highs[-2] and lows[-1]>lows[-2]:return "Bullish"
    if highs[-1]<highs[-2] and lows[-1]<lows[-2]:return "Bearish"
    return "Mixed"
