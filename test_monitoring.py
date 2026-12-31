"""Local monitoring integration, data minimization and alert behavior."""
import json
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import atlas
import monitoring as m
from test_serve import Request


class Monitoring(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory();self.addCleanup(temp.cleanup)
        store=Path(temp.name)/".quo-vadis"/"monitoring"/"events.sqlite3"
        p=patch.object(m,"STORE",store);p.start();self.addCleanup(p.stop)
        self.addCleanup(m.ACTIVE.clear)

    def config(self,*categories):
        c=m.defaults()
        for k in categories:c["categories"][k]["enabled"]=True
        return c

    def test_opt_in_and_actual_compass(self):
        with patch.dict("os.environ",QV_COMPASS_MODEL=""),patch("atlas.retrieval.generate") as model:
            atlas.ask("atlas-compass","Apa itu Atlas Compass?",4141)
            self.assertFalse(m.STORE.exists())
            c=self.config("rag");c["categories"]["rag"]["targets"]=["atlas-compass"];m.configure(c)
            atlas.ask("atlas-compass","Apa itu Atlas Compass?",4141)
            with m.observe("rag","not-selected"):pass
            d=m.dashboard()
            self.assertEqual(d["event_count"],1);self.assertEqual(d["events"][0]["target"],"atlas-compass")
            self.assertGreater(d["events"][0]["metrics"]["evidence_chars"],0)
            model.assert_not_called()
            self.assertEqual(m.STORE.stat().st_mode&0o077,0)
            self.assertNotIn(b"Apa itu Atlas Compass",m.STORE.read_bytes())

    def test_alert_ack_recovery_stale_threshold_and_retention(self):
        c=self.config("ai");c["categories"]["ai"].update(failure_threshold=2,stale_minutes=1)
        m.configure(c)
        for _ in range(2):
            with self.assertRaises(ValueError),m.observe("ai","profile"):raise ValueError("secret")
        d=m.dashboard();self.assertEqual(d["targets"][0]["status"],"critical")
        self.assertFalse(d["alerts"][0]["acknowledged"])
        d=m.acknowledge(d["alerts"][0]["id"]);self.assertTrue(d["alerts"][0]["acknowledged"])
        with m.observe("ai","profile") as event:
            event["metrics"]={"prompt_tokens":4,"completion_tokens":2,"password":"secret"}
        d=m.dashboard();self.assertEqual(d["alerts"],[]);self.assertEqual(d["usage"]["unknown"],2)
        self.assertEqual(d["usage"]["prompt_tokens"],4);self.assertNotIn("password",json.dumps(d))
        with sqlite3.connect(m.STORE) as db:db.execute("UPDATE events SET at=at-120")
        self.assertEqual(m.dashboard()["targets"][0]["status"],"stale")
        with sqlite3.connect(m.STORE) as db:db.execute("UPDATE events SET at=at-86400*100")
        self.assertEqual(m.dashboard()["event_count"],0)

    def test_active_privacy_clear_and_storage_failure(self):
        m.configure(self.config("task"))
        with m.observe("task","orchestration"):
            self.assertEqual(m.dashboard()["active"],1)
        self.assertEqual(m.dashboard()["active"],0)
        self.assertEqual(m.clear("task")["event_count"],0)
        token=m.SUPPRESSED.set(True)
        try:
            with m.observe("task","orchestration"):pass
        finally:m.SUPPRESSED.reset(token)
        self.assertEqual(m.dashboard()["event_count"],0)
        with patch.object(m,"database",side_effect=OSError):
            with m.observe("task","orchestration"):pass
            with self.assertRaisesRegex(RuntimeError,"original"),m.observe("task","orchestration"):raise RuntimeError("original")

    def test_resource_sampling_and_api_guards(self):
        def request(path,expected=200,data=None,**kwargs):
            r=Request("POST" if data is not None else "GET","/api/monitoring"+path,"127.0.0.1:4141",
                      body=json.dumps(data).encode() if data is not None else b"",**kwargs).wfile.getvalue()
            self.assertTrue(r.startswith(f"HTTP/1.0 {expected} ".encode()),r[:200])
            b=r.split(b"\r\n\r\n",1)[1]
            return json.loads(b) if b.startswith(b"{") else None
        request("/sample",400,{})
        request("/settings",403,self.config("system"),origin="http://other")
        request("/settings",400,{"bad":True})
        request("/settings",200,self.config("system"))
        d=request("/sample",200,{})
        self.assertEqual(d["event_count"],1)
        self.assertIn("disk_used_percent",d["events"][0]["metrics"])
        d=request("/sample",200,{})
        self.assertIn("cpu_percent",d["events"][0]["metrics"])
        self.assertEqual(request("/clear",200,{"category":"all"})["event_count"],0)
        self.assertEqual(Request("GET","/.quo-vadis/monitoring/events.sqlite3","127.0.0.1:4141").wfile.getvalue()[:12],b"HTTP/1.0 404")
