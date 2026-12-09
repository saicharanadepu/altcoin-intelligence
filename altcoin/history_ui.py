import json
import sqlite3
from pathlib import Path
import pandas as pd
import streamlit as st

def render(path="data/live_results.sqlite"):
    st.subheader("Historical Reports")
    if not Path(path).exists():
        st.info("No saved results yet.")
        return
    with sqlite3.connect(path) as db:
        tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {"live_batches","batch_metadata"}<=tables:
            st.info("No indexed historical batches yet.")
            return
        records=db.execute("SELECT b.batch,b.strategy,b.result,m.metadata FROM live_batches b JOIN batch_metadata m ON b.batch=m.batch").fetchall()
    summaries=[]; trades=[]
    for batch,strategy,raw,meta in records:
        identity=json.loads(meta)
        if not isinstance(identity,list) or len(identity)!=5: continue
        symbol,market,tf,start,end=identity
        r=json.loads(raw)
        base=dict(batch=batch,strategy=strategy,coin=symbol,market=market,timeframe=tf,start=start,end=end,status=r["status"])
        summaries.append(base)
        trades.extend({**base,**t} for t in r.get("trades",[]))
    if not summaries:
        st.info("No indexed reports available.")
        return
    batches=pd.DataFrame(summaries)
    for field in ("coin","market","timeframe","strategy","status"):
        options=sorted(batches[field].unique())
        chosen=st.multiselect(field,options,default=options,key="history_"+field)
        batches=batches[batches[field].isin(chosen)]
    if batches.empty:
        st.info("No matching batches.")
        return
    lo=st.date_input("Report range start",pd.to_datetime(batches.start).min().date(),key="hist_start")
    hi=st.date_input("Report range end",pd.to_datetime(batches.end).max().date(),key="hist_end")
    batches=batches[(batches.start<=str(hi))&(batches.end>=str(lo))]
    st.dataframe(batches,use_container_width=True)
    if not trades: return
    frame=pd.DataFrame(trades).merge(batches[["batch","strategy"]],on=["batch","strategy"],how="inner")
    sides=st.multiselect("Direction",["BUY","SHORT"],default=["BUY","SHORT"],key="hist_side")
    frame=frame[frame.side.isin(sides)].copy()
    if frame.empty:
        st.info("No completed trades for selection.")
        return
    frame["win"]=frame.pnl>0
    frame["loss"]=frame.pnl<0
    summary=frame.groupby(["coin","timeframe","strategy","side"]).agg(completed=("pnl","size"),wins=("win","sum"),losses=("loss","sum"),win_rate=("win","mean"),net_pnl=("pnl","sum")).reset_index()
    a,b,c=st.columns(3)
    a.metric("Completed trades",len(frame)); b.metric("Win rate",f"{frame.win.mean():.1%}"); c.metric("Net P&L",f"${frame.pnl.sum():.2f}")
    st.dataframe(summary,use_container_width=True)
    st.bar_chart(summary.groupby("strategy")[["wins","losses"]].sum())
    st.dataframe(frame,use_container_width=True)
    st.download_button("Export selected trades",frame.to_csv(index=False),"historical_trades.csv","text/csv")
