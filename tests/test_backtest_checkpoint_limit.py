from altcoin.backtest import run, BATCH_LIMIT

def test_completed_checkpoint_does_not_execute(monkeypatch):
    from altcoin import backtest
    def unexpected(*args, **kwargs):
        raise AssertionError("Completed batch must not evaluate")
    monkeypatch.setattr(backtest, "evaluate", unexpected)
    trade=dict(side="BUY",entry_time=0,exit_time=1,entry=100,stop=99,target=102,exit=102,reason="test",exit_reason="TP",fees=0,pnl=2)
    checkpoint=dict(next_index=0,trades=[trade]*BATCH_LIMIT,counts={},pending=None,position=None)
    rows=[dict(open=100,high=101,low=99,close=100,close_time=i) for i in range(3)]
    result=run("test",rows,checkpoint=checkpoint)
    assert result["status"]=="complete"
    assert result["completed"]==BATCH_LIMIT
    assert result["side_metrics"]["BUY"]["wins"]==BATCH_LIMIT
    assert result["side_metrics"]["SHORT"]["completed"]==0
