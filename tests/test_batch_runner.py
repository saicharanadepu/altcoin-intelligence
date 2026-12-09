from altcoin import batch_runner as b

def test_cache(tmp_path,monkeypatch):
    calls=[]
    def fake(*args,**kwargs):
        calls.append(1)
        return {"status":"complete","completed":200}
    monkeypatch.setattr(b,"run",fake)
    job=b.Job("ALT01","BTCUSDT","5M","all",(),{},"engine-v1")
    events=[]
    for _ in range(2):
        b.execute([job],tmp_path/"results.db",on_progress=events.append)
    assert len(calls)==1
    assert events[-1]["status"]=="cached"
