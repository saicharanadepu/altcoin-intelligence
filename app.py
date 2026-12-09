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
        import plotly.graph_objects as go
        from bisect import bisect_left
        stamps=[r["close_time"] for r in rows]
        entry_idx=bisect_left(stamps,trade["entry_time"])
        first=max(0,entry_idx-40)
        key=f"replay_{s}_{i}"
        if key not in st.session_state:
            st.session_state[key]=first
        speed=st.selectbox("Playback speed (candles per second)",[1,2,4],index=0)
        playing=st.toggle("Play",key=key+"_play")
        @st.fragment(run_every=1/speed if playing else None)
        def render_replay():
            if playing and st.session_state[key]<len(rows)-1:
                st.session_state[key]+=1
            left,right=st.columns(2)
            if left.button("Previous candle",key=key+"_prev"):
                st.session_state[key]=max(0,st.session_state[key]-1)
            if right.button("Next candle",key=key+"_next"):
                st.session_state[key]=min(len(rows)-1,st.session_state[key]+1)
            cursor=st.slider("Replay candle",0,len(rows)-1,key=key)
            state=replay(rows[max(0,cursor-149):cursor+1],trade,stamps[cursor])
            chart=pd.DataFrame(state["candles"])
            fig=go.Figure(go.Candlestick(x=chart.close_time,open=chart.open,high=chart.high,low=chart.low,close=chart.close,increasing_line_color="#16803c",decreasing_line_color="#c62828"))
            for k,color in (("entry","#2563eb"),("stop","#c62828"),("target","#16803c")):
                if k in state["trade"]:
                    fig.add_hline(y=state["trade"][k],line_dash="dash",line_color=color,annotation_text=k.upper())
            if "exit" in state["trade"] and chart.close_time.iloc[0]<=trade["exit_time"]:
                fig.add_scatter(x=[trade["exit_time"]],y=[trade["exit"]],mode="markers",name="Exit")
            fig.update_layout(template="plotly_white",xaxis_rangeslider_visible=False,height=550,margin=dict(l=10,r=10,t=25,b=10),yaxis_side="right")
            st.plotly_chart(fig,use_container_width=True)
            st.caption(str(stamps[cursor])+" | "+state["status"])
            st.write(state["trade"])
        render_replay()
