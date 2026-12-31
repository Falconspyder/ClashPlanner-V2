"""Persistent, local-only simulation service."""
from __future__ import annotations
import json,sqlite3,threading,time
from pathlib import Path
from engine import fresh,step,validate_settings

class Service:
    def __init__(self,path,worker=True):
        self.lock=threading.RLock()
        self.db=sqlite3.connect(str(path),check_same_thread=False)
        self.db.execute("CREATE TABLE IF NOT EXISTS snapshot (id INTEGER PRIMARY KEY CHECK(id=1), data TEXT NOT NULL)")
        self.db.execute("CREATE TABLE IF NOT EXISTS outcomes (episode INTEGER PRIMARY KEY, data TEXT NOT NULL)")
        self.db.commit()
        row=self.db.execute("SELECT data FROM snapshot WHERE id=1").fetchone()
        self.state=json.loads(row[0]) if row else fresh()
        self.running=False;self.remaining=0;self.rate=2;self.error=None;self.closed=False
        self.save()
        self.worker=threading.Thread(target=self._loop,daemon=True) if worker else None
        if self.worker:self.worker.start()

    def save(self):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO snapshot VALUES (1,?)",(json.dumps(self.state,separators=(",",":")),))
            if self.state["last_outcome"]:
                self.db.execute("INSERT OR REPLACE INTO outcomes VALUES (?,?)",(self.state["episode"],json.dumps(self.state["last_outcome"])))

    def _advance(self):
        self.state=step(self.state);self.save()

    def _loop(self):
        while not self.closed:
            delay=.1
            with self.lock:
                if self.running and self.remaining>0:
                    try:
                        self._advance();self.remaining-=1;delay=1/self.rate
                        if self.remaining==0:self.running=False
                    except Exception as e:
                        self.error=str(e);self.running=False;self.remaining=0
            time.sleep(delay)

    def snapshot(self):
        with self.lock:
            return {"data":json.loads(json.dumps(self.state)),"running":self.running,"remaining":self.remaining,
                    "rate":self.rate,"error":self.error}

    def advance(self,n=1):
        if isinstance(n,bool) or not isinstance(n,int) or not 1<=n<=100:raise ValueError("steps must be 1–100.")
        with self.lock:
            if self.running:raise ValueError("Pause before stepping.")
            self.error=None
            for _ in range(n):self._advance()
            return self.snapshot()

    def run(self,n,rate):
        if isinstance(n,bool) or not isinstance(n,int) or not 1<=n<=10_000:raise ValueError("Episodes must be 1–10000.")
        if isinstance(rate,bool) or not isinstance(rate,(int,float)) or rate not in (1,2,5,10,20):raise ValueError("Invalid rate.")
        with self.lock:
            self.running=True;self.remaining=n;self.rate=rate;self.error=None;return self.snapshot()

    def pause(self):
        with self.lock:
            self.running=False;return self.snapshot()

    def reset(self,seed=None):
        with self.lock:
            self.running=False;self.remaining=0;self.error=None
            self.state=fresh(self.state["seed"] if seed is None else seed,self.state["settings"])
            with self.db:self.db.execute("DELETE FROM outcomes")
            self.save();return self.snapshot()

    def configure(self,payload):
        with self.lock:
            if self.running:raise ValueError("Pause before editing configuration.")
            updated=validate_settings({**self.state["settings"],**payload})
            self.state["settings"]=updated
            self.state["ore"]=min(self.state["ore"],updated["storage_cap"]);self.state["energy"]=min(self.state["energy"],updated["storage_cap"])
            self.save();return self.snapshot()

    def outcomes(self):
        with self.lock:
            return [json.loads(r[0]) for r in self.db.execute("SELECT data FROM outcomes ORDER BY episode")]

    def close(self):
        self.closed=True
        if self.worker:self.worker.join(timeout=2)
        with self.lock:self.running=False;self.db.close()
