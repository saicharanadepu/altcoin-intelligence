# Backtesting Lab
Select coin, spot or futures, UTC date range, timeframe, optional HTF, strategies (single/multiple/all), risk settings and worker count. Load cached candles and report missing data. Run with 200 completed trades per configuration/timeframe/scenario cap. Show incremental counts, status, BUY/SHORT breakdown, wins/losses, net P&L, profit factor, drawdown, entry/SL/TP and reasons. Stop without a separate monitoring job. Save results with data and engine version; skip completed matching batches.

# Time Machine
Open from a selected historical trade or choose coin, timeframe, strategy and historical start. Replay closed candles one at a time, play/pause, speed and seek. Hide future candles and outcomes. Plot entry, SL, TP and exit only when known. Show strategy conditions and their timestamps; distinguish recorded evidence from reconstructed evidence. For currently running backtests, expose completed trade records incrementally; no live order execution. Support before-entry context and replay through exit. Preserve selected trade and batch identity.

# Pending
Native dashboard implementation, candle loader wiring, incremental per-trade persistence, exact signal evidence capture, replay controls, tests and deployment.
