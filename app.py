import pandas as pd
import streamlit as st
from pathlib import Path
from altcoin.candle_store import FRAMES,resample
from altcoin.backtest import run
from altcoin.time_machine import replay

st.set_page_config(page_title="Altcoin Intelligence",layout="wide")
st.title("Altcoin Intelligence")
lab,machine=st.tabs(["Backtesting Lab","Time Machine"])
with lab:
    symbol=st.text_input("Coin","SOLUSDT").strip().upper()
    market=st.selectbox("Market",["spot","um"])
    tf=st.selectbox("Timeframe",list(FRAMES))
    start=st.date_input("Start date")
    end=st.date_input("End date")
    strategies=st.multiselect("Strategies (initial directional adapters)",[f"ALT{i:02}" for i in list(range(1,4))+list(range(5,16))]+["TECH_ENGULFING","TECH_PINBAR","TECH_FIB_RETRACE"],default=["ALT01"])
    if st.button("Run backtest"):
        if not symbol.isalnum() or start>end or not strategies:
            st.error("Select valid inputs.")
        else:
            files=sorted((Path("data/candles")/market/symbol).glob("*.parquet"))
            if not files:
                st.error("No cached candles. Download historical archives first.")
            else:
                try:
                    lo=pd.Timestamp(start,tz="UTC"); hi=pd.Timestamp(end,tz="UTC")+pd.Timedelta(days=1)
                    frame=pd.concat([pd.read_parquet(p) for p in files],ignore_index=True)
                    frame=resample(frame,tf,hi)
                    frame=frame[frame.open_time>=lo]
                    if frame.empty:
                        raise ValueError("No candles in selected range")
                    expected=pd.date_range(lo,hi,freq=f"{FRAMES[tf]}min",inclusive="left")
                    if not frame.open_time.reset_index(drop=True).equals(pd.Series(expected,name="open_time")):
                        raise ValueError("Incomplete date range; fill missing historical candles first")
                    rows=frame.to_dict("records")
                    results={}
                    progress=st.progress(0)
                    for i,s in enumerate(strategies):
                        results[s]=run(s,rows)
                        progress.progress((i+1)/len(strategies),text=s)
                    st.session_state["results"]=results
                    st.session_state["replay_rows"]=rows
                except Exception as exc:
                    st.error(str(exc))
    results=st.session_state.get("results",{})
    if results:
        summary=pd.DataFrame([{ "strategy":s,**{k:r[k] for k in ("completed","wins","losses","win_rate","net_pnl","status")}} for s,r in results.items()])
        st.dataframe(summary,use_container_width=True)
        st.bar_chart(summary.set_index("strategy")[["wins","losses"]])
        for s,r in results.items():
            with st.expander(s):
                st.dataframe(r["trades"],use_container_width=True)
with machine:
    results=st.session_state.get("results",{})
    choices=[(s,i) for s,r in results.items() for i in range(len(r["trades"]))]
    if not choices:
        st.info("Run a backtest with completed trades first.")
    else:
        s,i=st.selectbox("Select trade",choices,format_func=lambda x:f"{x[0]} — trade {x[1]+1}")
        trade=results[s]["trades"][i]
        rows=st.session_state["replay_rows"]
        cursor=st.slider("Replay candle",0,len(rows)-1,0,key=f"replay_{s}_{i}")
        state=replay(rows,trade,rows[cursor]["close_time"])
        st.write(state["status"])
        chart=pd.DataFrame(state["candles"]).set_index("close_time")
        for k in ("entry","stop","target"):
            if k in state["trade"]: chart[k]=state["trade"][k]
        st.line_chart(chart[[k for k in ("close","entry","stop","target") if k in chart]])
        st.write(state["trade"])
