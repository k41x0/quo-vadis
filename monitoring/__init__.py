"""Opt-in, private local workspace telemetry. No provider probes or content logging."""
from contextlib import contextmanager, closing
from contextvars import ContextVar
from pathlib import Path
from threading import RLock, Event, Thread
from time import time, monotonic, process_time
import json
import math
import os
import re
import shutil
import sqlite3
import sys

STORE = Path(__file__).resolve().parents[1]/".quo-vadis"/"monitoring"/"events.sqlite3"
CATEGORIES = ("ai", "rag", "agent", "task", "memory", "system")
METRICS = {"ai": ("prompt_tokens", "completion_tokens"), "rag": ("evidence_chars", "prompt_tokens", "completion_tokens", "generation_attempted"),
           "agent": ("model_attempted",), "task": ("selected", "model_calls"), "memory": ("chars", "memory_count", "history_count"),
           "system": ("cpu_percent", "peak_rss_mb", "disk_used_percent")}
LOCK = RLock()
SUPPRESSED = ContextVar("monitoring_suppressed", default=False)
ACTIVE = {}
MAX_EVENTS = 5000
SAFE_ID = re.compile(r"[A-Za-z0-9_-]{1,80}\Z")
ERRORS = (OSError, sqlite3.Error, ValueError, TypeError, KeyError)


class MonitoringError(ValueError):
    pass


def defaults():
    return {"retention_days": 14, "sample_seconds": 0, "categories": {
        k: {"enabled": False, "targets": [], "alerts": True, "failure_threshold": 3,
            "latency_ms": 0, "stale_minutes": 0, "record_metrics": True,
            "cpu_percent": 0, "peak_rss_mb": 0, "disk_used_percent": 0} for k in CATEGORIES}}


def require(condition):
    if not condition:
        raise MonitoringError("Pengaturan monitoring tidak valid.")


def validate(value):
    base = defaults()
    require(isinstance(value, dict) and set(value) == set(base))
    require(type(value["retention_days"]) is int and 1 <= value["retention_days"] <= 90)
    require(type(value["sample_seconds"]) is int and (value["sample_seconds"] == 0 or 15 <= value["sample_seconds"] <= 3600))
    require(isinstance(value["categories"], dict) and set(value["categories"]) == set(CATEGORIES))
    for key, rule in value["categories"].items():
        require(isinstance(rule, dict) and set(rule) == set(base["categories"][key]))
        for flag in ("enabled", "alerts", "record_metrics"):
            require(type(rule[flag]) is bool)
        for name, low, high in (("failure_threshold",1,20),("latency_ms",0,600000),("stale_minutes",0,43200),
                                ("cpu_percent",0,10000),("peak_rss_mb",0,1000000),("disk_used_percent",0,100)):
            require(type(rule[name]) is int and low <= rule[name] <= high)
        targets = rule["targets"]
        require(isinstance(targets,list) and len(targets)<=500 and all(isinstance(t,str) and SAFE_ID.fullmatch(t) for t in targets)
                and len(set(targets))==len(targets))
    return value


@contextmanager
def database(create=False):
    # Do not follow symlinks, or open a store with loose permissions.
    for p in (STORE.parent.parent, STORE.parent, STORE):
        if p.is_symlink():
            raise OSError("Unsafe monitoring path")
    if not STORE.exists():
        if not create:
            yield None
            return
        STORE.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        STORE.parent.chmod(0o700)
        fd=os.open(STORE,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        os.close(fd)
    if not STORE.is_file() or (os.name=="posix" and STORE.stat().st_mode & 0o077):
        raise OSError("Unsafe monitoring store")
    with closing(sqlite3.connect(STORE,timeout=2)) as db, db:
        db.row_factory=sqlite3.Row
        db.execute("CREATE TABLE IF NOT EXISTS config (id INTEGER PRIMARY KEY CHECK(id=1), value TEXT NOT NULL)")
        db.execute("""CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT, at REAL, category TEXT, target TEXT, status TEXT,
            duration_ms INTEGER, metrics TEXT, acknowledged INTEGER DEFAULT 0)""")
        yield db


def configuration(db):
    row=db.execute("SELECT value FROM config WHERE id=1").fetchone() if db is not None else None
    return validate(json.loads(row[0])) if row else defaults()


def prune(db, config):
    db.execute("DELETE FROM events WHERE at < ?",(time()-86400*config["retention_days"],))
    db.execute("DELETE FROM events WHERE id NOT IN (SELECT id FROM events ORDER BY id DESC LIMIT ?)",(MAX_EVENTS,))


def selected(config, category, target):
    rule=config["categories"][category]
    return rule["enabled"] and (not rule["targets"] or target in rule["targets"])


def configure(value):
    validate(value)
    with LOCK, database(True) as db:
        db.execute("INSERT OR REPLACE INTO config VALUES (1,?)",(json.dumps(value),))
        prune(db,value)
    return dashboard()


def clean_metrics(category, metrics):
    result={}
    for key in METRICS[category]:
        value=metrics.get(key)
        if type(value) in (int,float) and math.isfinite(value) and 0<=value<=10**12:
            result[key]=value
    return result


@contextmanager
def observe(category, target):
    """Telemetry must never change the observed operation's success or failure."""
    event={"status":"ok","metrics":{}}
    active=None
    start=monotonic()
    if not SUPPRESSED.get() and category in CATEGORIES and isinstance(target,str) and SAFE_ID.fullmatch(target):
        try:
            with LOCK, database() as db:
                if selected(configuration(db),category,target):
                    active=object()
                    ACTIVE[active]=(category,target)
        except ERRORS:
            pass
    try:
        yield event
    except BaseException:
        event["status"]="failed"
        raise
    finally:
        if active is not None:
            try:
                with LOCK, database() as db:
                    ACTIVE.pop(active,None)
                    config=configuration(db)
                    if db is not None and selected(config,category,target):
                        rule=config["categories"][category]
                        metrics=clean_metrics(category,event["metrics"]) if rule["record_metrics"] else {}
                        status=event["status"] if event["status"] in ("ok","failed","degraded") else "failed"
                        db.execute("INSERT INTO events(at,category,target,status,duration_ms,metrics) VALUES (?,?,?,?,?,?)",
                                   (time(),category,target,status,round((monotonic()-start)*1000),json.dumps(metrics)))
                        prune(db,config)
            except ERRORS + (OverflowError,):
                pass


def dashboard():
    with LOCK, database() as db:
        config=configuration(db)
        if db is not None:
            prune(db,config)
            events=[dict(row,metrics=json.loads(row["metrics"])) for row in db.execute("SELECT * FROM events ORDER BY id DESC")]
        else:
            events=[]
        active=list(ACTIVE.values())
        active=[(c,t) for c,t in active if selected(config,c,t)]
    groups={}
    for e in events:
        key=(e["category"],e["target"])
        if selected(config,*key):groups.setdefault(key,[]).append(e)
    for c,r in config["categories"].items():
        if r["enabled"]:
            for t in r["targets"]:groups.setdefault((c,t),[])
    for key in active:groups.setdefault(key,[])
    targets=[];alerts=[]
    for (c,t), rows in groups.items():
        rule=config["categories"][c]; latest=rows[0] if rows else None
        status="unknown"; reasons=[]
        if latest:
            failures=0
            for row in rows:
                if row["status"]!="failed":break
                failures+=1
            status={"ok":"healthy","degraded":"warning","failed":"warning"}[latest["status"]]
            if failures>=rule["failure_threshold"]:status="critical";reasons.append("failure_threshold")
            if latest["status"]=="degraded":reasons.append("degraded")
            if rule["latency_ms"] and latest["duration_ms"]>=rule["latency_ms"]:
                if status!="critical":status="warning"
                reasons.append("latency")
            if c=="system":
                for key in ("cpu_percent","peak_rss_mb","disk_used_percent"):
                    if rule[key] and latest["metrics"].get(key,-1)>=rule[key]:
                        if status!="critical":status="warning"
                        reasons.append(key)
            if rule["stale_minutes"] and time()-latest["at"]>=rule["stale_minutes"]*60:
                if status=="healthy":status="stale"
                reasons.append("stale")
            if reasons and rule["alerts"]:
                alerts.append({"id":latest["id"],"category":c,"target":t,"status":status,"reasons":reasons,
                               "acknowledged":bool(latest["acknowledged"])})
        targets.append({"category":c,"target":t,"status":status,"count":len(rows),"active":active.count((c,t)),
                        "latest":latest})
    usage=[r for r in events if r["category"]=="ai" or r["category"]=="rag" and r["metrics"].get("generation_attempted")]
    known=[r for r in usage if all(k in r["metrics"] for k in ("prompt_tokens","completion_tokens"))]
    return {"config":config,"targets":targets,"alerts":alerts,"events":events[:100],
            "usage":{"observations":len(usage),"known":len(known),"unknown":len(usage)-len(known),
                     **{k:sum(r["metrics"][k] for r in known) for k in ("prompt_tokens","completion_tokens")}},
            "active":len(active),"event_count":len(events)}


def acknowledge(ident):
    require(type(ident) is int and ident>0)
    with LOCK, database() as db:
        require(db is not None)
        db.execute("UPDATE events SET acknowledged=1 WHERE id=?",(ident,))
    return dashboard()


def clear(category):
    require(category=="all" or category in CATEGORIES)
    with LOCK, database() as db:
        if db is not None:
            if category=="all":db.execute("DELETE FROM events")
            else:db.execute("DELETE FROM events WHERE category=?",(category,))
    return dashboard()


CPU = None


def sample():
    global CPU
    with LOCK, database() as db:
        require(selected(configuration(db),"system","local"))
    with observe("system","local") as e:
        with LOCK:
            now=(monotonic(),process_time())
            if CPU and now[0]>CPU[0]:
                e["metrics"]["cpu_percent"]=round(100*(now[1]-CPU[1])/(now[0]-CPU[0]),2)
            CPU=now
        try:
            import resource
            e["metrics"]["peak_rss_mb"]=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/(1024**2 if sys.platform=="darwin" else 1024),2)
        except (ImportError,OSError):
            pass
        disk=shutil.disk_usage(STORE.parent)
        e["metrics"]["disk_used_percent"]=round(100*disk.used/disk.total,2)
    return dashboard()


@contextmanager
def scheduler():
    stop=Event()
    def loop():
        last=0
        while not stop.wait(1):
            try:
                with LOCK, database() as db:
                    config=configuration(db)
                    interval=config["sample_seconds"]
                if interval and selected(config,"system","local") and monotonic()-last>=interval:
                    last=monotonic()
                    sample()
            except ERRORS:
                pass
    thread=Thread(target=loop,daemon=True)
    thread.start()
    try:yield
    finally:
        stop.set()
        thread.join(timeout=3)


def operation(route, data):
    if route=="settings":return configure(data)
    if route=="sample" and not data:return sample()
    if route=="ack" and set(data)=={"id"}:return acknowledge(data["id"])
    if route=="clear" and set(data)=={"category"}:return clear(data["category"])
    raise MonitoringError("Operasi monitoring tidak valid.")
