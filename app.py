import pandas as pd
import streamlit as st
from pathlib import Path
from altcoin.candle_store import FRAMES,resample,load_range
from altcoin.live_session import LiveSession
from altcoin.backtest import BATCH_LIMIT
from altcoin.catalog import catalog,selectable
from altcoin.time_machine import replay

st.set_page_config(page_title="Altcoin Intelligence",layout="wide")
st.title("Altcoin Intelligence")
lab,machine,history=st.tabs(["Backtesting Lab","Time Machine","Historical Reports"])
with lab:
    symbol=st.text_input("Coin","SOLUSDT").strip().upper()
    market=st.selectbox("Market",["spot","um"])
    tf=st.selectbox("Timeframe",list(FRAMES))
    start=st.date_input("Start date")
    end=st.date_input("End date")
    use_btc=st.checkbox("Include synchronized BTC momentum",value=False)
    original_context=st.checkbox("Include original HTF and liquidity strategies",value=True)
    unlock_file=st.file_uploader("Historical unlock revisions (CSV)",type=["csv"])
    st.caption("Required columns: event_id, published_at, source, status, symbol, unlock_at, quantity, circulating_supply. Use verified publication dates and exact USDT symbols.")
    market_file=st.file_uploader("Historical market observations (CSV)",type=["csv"])
    derivatives_path=Path("data/derivatives.sqlite")
    use_derivatives=st.checkbox("Use cached Binance derivatives",disabled=market_file is not None or not derivatives_path.is_file())
    if st.button("Download Binance derivatives"):
        try:
            from altcoin.derivatives_download import download
            from altcoin.derivatives_cache import save
            from datetime import datetime,timezone
            lo=pd.Timestamp(start,tz="UTC").to_pydatetime()
            hi=min((pd.Timestamp(end,tz="UTC")+pd.Timedelta(days=1)).to_pydatetime(),datetime.now(timezone.utc))
            with st.spinner("Downloading funding and open interest"):
                records,errors=download(symbol,lo,hi)
                added=save(derivatives_path,records)
            st.write({"observations":len(records),"new":added,"errors":errors})
            st.caption("Downloaded observations are available only from their recorded retrieval time; historical availability is not assumed.")
        except Exception as exc:
            st.error(str(exc))
    sector=st.text_input("Sector identifier (optional)").strip().upper() or None
    use_sector=st.checkbox("Calculate fixed-basket sector rotation")
    sector_input=st.text_input("Sector basket (comma-separated USDT symbols)",disabled=not use_sector)
    market_input=st.text_input("Market basket (comma-separated USDT symbols)",disabled=not use_sector)
    options=selectable(historical_context=original_context)
    if use_sector: options=list(dict.fromkeys(options+["ALT19"]))
    if use_btc: options=list(dict.fromkeys(options+["ALT18"]))
    if use_derivatives and market_file is None: options=list(dict.fromkeys(options+["ALT17"]))
    if market_file is not None: options=list(dict.fromkeys(options+["ALT17","ALT18"]+(["ALT19"] if sector else [])))
    archive_path=Path("data/unlock_observations.sqlite")
    use_archive=st.checkbox("Use collected unlock archive",disabled=not archive_path.is_file() or unlock_file is not None)
    if unlock_file is not None or use_archive: options=list(dict.fromkeys(options+["ALT20"]+[r["id"] for r in catalog() if r["readiness"]=="unlock_context"]))
    if market_file is not None or use_derivatives:
        options=list(dict.fromkeys(options+[f"COM05:{level}" for level in ("Basic","Balanced","Strong")]))
        if unlock_file is not None or use_archive:
            options=list(dict.fromkeys(options+[f"COM09:{level}" for level in ("Basic","Balanced","Strong")]))
    if (use_sector and use_btc) or market_file is not None:
        options=list(dict.fromkeys(options+[f"COM06:{level}" for level in ("Basic","Balanced","Strong")]))
    if market_file is not None and (unlock_file is not None or use_archive):
        options=list(dict.fromkeys(options+[f"COM10:{level}" for level in ("Basic","Balanced","Strong")]))
    all_strategies=st.checkbox("Select all available strategies")
    strategies=options if all_strategies else st.multiselect("Strategies",options,default=["ALT01"])
    with st.expander("Strategy readiness and dependencies"):
        st.dataframe(pd.DataFrame(catalog()),use_container_width=True)
    workers=st.number_input("Workers",1,8,2)
    active=st.session_state.get("live_session")
    if st.button("Run backtest",disabled=active is not None and not active.done()):
        if not symbol.isalnum() or start>end or not strategies:
            st.error("Select valid inputs.")
        else:
            try:
                progress=st.progress(0,text="Preparing historical candles")
                frame=load_range(symbol,start,end,market,on_progress=lambda done,total,label:progress.progress(done/total,text=f"{done}/{total} days ready — {label}"))
                hi=pd.Timestamp(end,tz="UTC")+pd.Timedelta(days=1)
                from altcoin.historical_context import build_context
                revisions=None
                unlock_digest=None
                if unlock_file is not None:
                    import hashlib,tempfile
                    from altcoin.unlock_store import load_csv
                    payload=unlock_file.getvalue()
                    unlock_digest=hashlib.sha256(payload).hexdigest()
                    with tempfile.TemporaryDirectory() as folder:
                        path=Path(folder)/"unlock.csv"
                        path.write_bytes(payload)
                        revisions=load_csv(path)
                    if not revisions: raise ValueError("Unlock CSV contains no revisions")
                elif use_archive:
                    import hashlib
                    from altcoin.unlock_collector import load_observations
                    revisions=load_observations(archive_path)
                    if not revisions: raise ValueError("Unlock archive is empty")
                    unlock_digest=hashlib.sha256(repr(revisions).encode()).hexdigest()
                market_records=None
                market_digest=None
                if market_file is not None:
                    import hashlib,tempfile
                    from altcoin.context_store import load_csv as load_market
                    payload=market_file.getvalue()
                    market_digest=hashlib.sha256(payload).hexdigest()
                    with tempfile.TemporaryDirectory() as folder:
                        path=Path(folder)/"market.csv"
                        path.write_bytes(payload)
                        market_records=load_market(path)
                    if not market_records: raise ValueError("Market CSV contains no observations")
                elif use_derivatives:
                    import hashlib
                    from altcoin.derivatives_cache import load
                    market_records=load(derivatives_path,symbol)
                    if not market_records: raise ValueError("No cached derivatives for selected symbol")
                    market_digest=hashlib.sha256(repr(market_records).encode()).hexdigest()
                    if not any(r.published_at<hi for r in market_records):
                        raise ValueError("No cached observations were available during the selected period")
                btc_frame=None
                btc_digest=None
                if use_btc:
                    import hashlib
                    btc_frame=frame if symbol=="BTCUSDT" else load_range("BTCUSDT",start,end,market,on_progress=lambda done,total,label:progress.progress(done/total,text=f"BTC: {done}/{total} days — {label}"))
                    btc_digest=hashlib.sha256(pd.util.hash_pandas_object(btc_frame,index=False).values.tobytes()).hexdigest()
                sector_at=None
                sector_digest=None
                if use_sector:
                    import hashlib
                    from altcoin.sector_context import build_sector_context
                    def parse_basket(value):
                        items=list(dict.fromkeys(x.strip().upper() for x in value.split(",") if x.strip()))
                        if not 2<=len(items)<=20 or any(not x.isalnum() or not x.endswith("USDT") for x in items):
                            raise ValueError("Each basket requires 2–20 exact USDT symbols")
                        return items
                    sector_symbols=parse_basket(sector_input)
                    market_symbols=parse_basket(market_input)
                    if symbol not in sector_symbols: raise ValueError("Selected coin must belong to sector basket")
                    frames={}
                    digest=hashlib.sha256(repr((sector_symbols,market_symbols)).encode())
                    for asset in sorted(set(sector_symbols+market_symbols)):
                        frames[asset]=frame if asset==symbol else btc_frame if asset=="BTCUSDT" and btc_frame is not None else load_range(asset,start,end,market,on_progress=lambda done,total,label:progress.progress(done/total,text=f"{asset}: {done}/{total} days — {label}"))
                        digest.update(pd.util.hash_pandas_object(frames[asset],index=False).values.tobytes())
                    sector_digest=digest.hexdigest()
                    sector_at=build_sector_context(frames,sector_symbols,market_symbols)
                context_at=build_context(frame,tf,symbol=symbol,unlock_revisions=revisions,market_records=market_records,sector=sector,btc_frame=btc_frame,sector_at=sector_at)
                frame=resample(frame,tf,hi)
                rows=frame.to_dict("records")
                st.session_state["live_session"]=LiveSession(strategies,rows,workers,identity=[symbol,market,tf,str(start),str(end),unlock_digest,market_digest,sector,btc_digest,sector_digest],context_at=context_at)
                st.session_state["replay_rows"]=rows
            except Exception as exc:
                st.error(str(exc))
    @st.fragment(run_every=1)
    def live_report():
        session=st.session_state.get("live_session")
        if session is None:
            return
        if st.button("Stop execution",disabled=session.done()):
            session.stop()
        results=session.snapshot()
        all_trades=[t for r in results.values() for t in r["trades"]]
        total=len(all_trades)
        wins=sum(t["pnl"]>0 for t in all_trades)
        losses=sum(t["pnl"]<0 for t in all_trades)
        a,b,c,d=st.columns(4)
        a.metric("Completed trades",total)
        b.metric("Win rate",f"{100*wins/total:.1f}%" if total else "—")
        c.metric("Net P&L",f"${sum(t['pnl'] for t in all_trades):,.2f}")
        d.metric("Finished strategies",sum(r["status"] in ("complete","insufficient_sample") for r in results.values()))
        if total:
            import plotly.express as px
            left,right=st.columns(2)
            left.plotly_chart(px.pie(names=["Wins","Losses","Breakeven"],values=[wins,losses,total-wins-losses],hole=.45),use_container_width=True)
            directional=pd.DataFrame(all_trades).groupby("side").pnl.agg(completed="count",net_pnl="sum",wins=lambda p:(p>0).sum(),losses=lambda p:(p<0).sum())
            directional["win_rate_pct"]=100*directional.wins/directional.completed
            right.dataframe(directional,use_container_width=True)
        summary=[]
        for s,r in results.items():
            trades=r["trades"]
            wins=sum(t["pnl"]>0 for t in trades)
            losses=sum(t["pnl"]<0 for t in trades)
            summary.append(dict(strategy=s,status=r["status"],completed=len(trades),wins=wins,losses=losses,win_rate_pct=100*wins/len(trades) if trades else None,net_pnl=sum(t["pnl"] for t in trades)))
            with st.expander(s+" | "+str(len(trades))+" /"+str(BATCH_LIMIT)+" | "+r["status"]):
                st.progress(min(1,len(trades)/BATCH_LIMIT))
                if trades:
                    table=pd.DataFrame(trades)
                    st.dataframe(table,use_container_width=True)
                    st.dataframe(table.groupby("side").pnl.agg(["count","sum"]))
                if "error" in r: st.error(r["error"])
        summary=pd.DataFrame(summary)
        st.dataframe(summary,use_container_width=True)
        st.bar_chart(summary.set_index("strategy")[["wins","losses"]])
    live_report()
with machine:
    session=st.session_state.get("live_session")
    st.button("Refresh available trades")
    results=session.snapshot() if session else {}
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

with history:
    from altcoin.history_ui import render
    render()
