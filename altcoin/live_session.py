"""Session-owned execution; no separate monitoring job."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event,Lock
from copy import deepcopy
from .backtest import run

class LiveSession:
    def __init__(self,strategies,rows,workers=2):
        if not 1<=workers<=8:
            raise ValueError("Invalid worker count")
        self.rows=tuple(rows)
        self.lock=Lock()
        self.stop_event=Event()
        self.results={s:{"status":"waiting","trades":[]} for s in strategies}
        self.pool=ThreadPoolExecutor(max_workers=workers)
        self.futures=[self.pool.submit(self._run,s) for s in self.results]
        self.pool.shutdown(wait=False)

    def _run(self,s):
        with self.lock:
            self.results[s]["status"]="running"
        def on_trade(trade):
            with self.lock:
                self.results[s]["trades"].append(trade)
        try:
            result=run(s,self.rows,should_stop=self.stop_event.is_set,on_trade=on_trade)
            with self.lock:
                self.results[s]=result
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
