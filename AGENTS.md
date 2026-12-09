# Development rules
Preserve source strategy IDs and logic; audit exact counts before migration. Never commit secrets or private portfolio data. Use confirmed candles, point-in-time unlock data, separate spot and futures, realistic fees and funding. No live orders. No separate monitoring runner. Test every change.

## Backtesting batch policy
Target and cap each configuration/timeframe/scenario batch at 200 completed trades, replacing the earlier 500 target. Persist results and checkpoints; resume unfinished batches without repeating completed ones. Flag win rate below 20% only after 200 completed trades; insufficient samples remain inconclusive. Record BUY and SHORT separately in reports. Do not fabricate trades to reach the target.
