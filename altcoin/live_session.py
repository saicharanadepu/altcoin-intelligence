"""Session-owned execution; no separate monitoring job."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event,Lock
from copy import deepcopy
import sqlite3,json,hashlib
from pathlib import Path
import pandas as pd
from .backtest import run

class LiveSession:
    def __init__(self,strategies,rows,workers=2,*,identity=None,db_path='data/live_results.sqlite'):
        if not 1<=workers<=8:
            raise ValueError("Invalid worker count")
        self.rows=tuple(rows)
        self.db_path=db_path
        Path(db_path).parent.mkdir(parents=True,exist_ok=True)
        self.identity=hashlib.sha256(json.dumps([identity,self.rows,'engine-v1'],default=str,sort_keys=True).encode()).hexdigest()
        with sqlite3.connect(db_path) as db:
            db.execute('CREATE TABLE IF NOT EXISTS live_batches (batch TEXT, strategy TEXT, result TEXT, PRIMARY KEY(batch,strategy))')
        self.lock=Lock()
        self.stop_event=Event()
        self.results={s:{"status":"waiting","trades":[]} for s in strategies}
        self.pool=ThreadPoolExecutor(max_workers=workers)
        self.futures=[]
        for s in self.results:
            with sqlite3.connect(self.db_path) as db:
                cached=db.execute('SELECT result FROM live_batches WHERE batch=? AND strategy=?',(self.identity,s)).fetchone()
            if cached:
                result=json.loads(cached[0])
                if result['status']=='complete' or (result['status']=='insufficient_sample' and not any(result.get('evaluation_counts',{}).get(k) for k in ('blocked','error'))):
                    for t in result['trades']:
                        for k in ('entry_time','exit_time'): t[k]=pd.Timestamp(t[k])
                    self.results[s]=result
                    continue
            self.futures.append(self.pool.submit(self._run,s))
        self.pool.shutdown(wait=False)

    def _save(self,s,result):
        with sqlite3.connect(self.db_path,timeout=30) as db:
            db.execute('INSERT OR REPLACE INTO live_batches VALUES (?,?,?)',(self.identity,s,json.dumps(result,default=str)))

    def _run(self,s):
        with self.lock:
            self.results[s]["status"]="running"
        def on_trade(trade):
            with self.lock:
                self.results[s]["trades"].append(trade)
                self._save(s,self.results[s])
        try:
            result=run(s,self.rows,should_stop=self.stop_event.is_set,on_trade=on_trade)
            with self.lock:
                self.results[s]=result
                self._save(s,result)
        except Exception as exc:
            with self.lock:
                self.results[s].update(status="error",error=str(exc))

    def stop(self):
        self.stop_event.set()

    def snapshot(self):
        with self.lock:
            return deepcopy(self.results)

    def done(self):
        return all(f.done() for f in self.futures)
