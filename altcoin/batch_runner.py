"""Single-controller batch runner. Interrupted batches resume; completed batches are reused."""
import hashlib
import json
import sqlite3
from contextlib import closing
import pandas as pd
from .backtest import BATCH_LIMIT
from concurrent.futures import ThreadPoolExecutor,wait,FIRST_COMPLETED
from dataclasses import dataclass
from .backtest import run

@dataclass(frozen=True)
class Job:
    strategy:str
    symbol:str
    timeframe:str
    scenario:str
    rows:tuple
    settings:dict
    data_version:str

    def key(self):
        payload=[self.strategy,self.symbol,self.timeframe,self.scenario,self.rows,self.settings,self.data_version,BATCH_LIMIT,"directional-v2"]
        return hashlib.sha256(json.dumps(payload,sort_keys=True,default=str).encode()).hexdigest()

def execute(jobs,db_path,*,workers=2,stop_event=None,on_progress=lambda event:None):
    if not isinstance(workers,int) or not 1<=workers<=8:
        raise ValueError("Workers must be between 1 and 8")
    def stopped():
        return stop_event is not None and stop_event.is_set()
    def task(job, key, checkpoint):
        if checkpoint and job.rows:
            def restore(value, sample):
                return pd.Timestamp(value) if isinstance(sample,pd.Timestamp) else value
            sample=job.rows[0]
            for trade in checkpoint["trades"]:
                trade["entry_time"]=restore(trade["entry_time"],sample.get("open_time",sample["close_time"]))
                trade["exit_time"]=restore(trade["exit_time"],sample["close_time"])
            if checkpoint["position"]:
                checkpoint["position"][3]=restore(checkpoint["position"][3],sample.get("open_time",sample["close_time"]))
        def save(state):
            with closing(sqlite3.connect(db_path,timeout=30)) as conn, conn:
                conn.execute("INSERT OR REPLACE INTO checkpoints VALUES (?,?)",(key,json.dumps(state,default=str)))
        return run(job.strategy,job.rows,should_stop=stopped,checkpoint=checkpoint,on_checkpoint=save,**job.settings)
    db=sqlite3.connect(db_path)
    try:
        db.execute("CREATE TABLE IF NOT EXISTS batches (key TEXT PRIMARY KEY, result TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS checkpoints (key TEXT PRIMARY KEY, state TEXT NOT NULL)")
        db.commit()
        pending=iter(jobs); active={}; seen=set(); exhausted=False
        with ThreadPoolExecutor(max_workers=workers) as pool:
            while active or not exhausted:
                while not exhausted and not stopped() and len(active)<workers:
                    job=next(pending,None)
                    if job is None:
                        exhausted=True; break
                    key=job.key()
                    if key in seen: continue
                    seen.add(key)
                    cached=db.execute("SELECT result FROM batches WHERE key=?",(key,)).fetchone()
                    if cached:
                        on_progress(dict(key=key,job=job,status="cached",result=json.loads(cached[0])))
                        continue
                    saved=db.execute("SELECT state FROM checkpoints WHERE key=?",(key,)).fetchone()
                    active[pool.submit(task,job,key,json.loads(saved[0]) if saved else None)]=(key,job)
                    on_progress(dict(key=key,job=job,status="running"))
                if not active: break
                done,_=wait(active,timeout=0.25,return_when=FIRST_COMPLETED)
                for future in done:
                    key,job=active.pop(future)
                    try:
                        result=future.result()
                    except Exception as exc:
                        on_progress(dict(key=key,job=job,status="error",error=str(exc)))
                        continue
                    status=result["status"]
                    if status=="complete" or (status=="insufficient_sample" and not result.get("evaluation_counts",{}).get("blocked") and not result.get("evaluation_counts",{}).get("error")):
                        db.execute("INSERT OR REPLACE INTO batches VALUES (?,?)",(key,json.dumps(result,default=str)))
                        db.execute("DELETE FROM checkpoints WHERE key=?",(key,))
                        db.commit()
                    on_progress(dict(key=key,job=job,status=status,result=result))
    finally:
        db.close()
