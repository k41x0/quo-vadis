"""Selective agent routing; no external providers, credentials or private data."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest.mock import patch
import json
import unittest

import agents
import ai
import atlas
from test_ai import RegistryHarness, service
from test_serve import Request


class AgentTests(RegistryHarness):
    def setUp(self):
        super().setUp()
        p=patch.object(agents,"STORE",self.folder/"agents"/"registry.json");p.start();self.addCleanup(p.stop)
        p=patch.object(atlas,"DATABASE",self.folder/"atlas.sqlite3");p.start();self.addCleanup(p.stop)
        self.fixture=service();self.server=self.fixture.__enter__();self.addCleanup(self.fixture.__exit__,None,None,None)
        self.a=self.account_model("key-A")
        self.b=self.account_model("key-B")
        self.server.calls.clear()

    def account_model(self, key):
        value=ai.operation("save",{"name":key,"connector":"standard","endpoint":f"http://127.0.0.1:{self.server.server_port}/v1","credential":key},4141)["account"]
        return {"id":value["id"],"revision":value["revision"],"model":value["models"][0]["key"]}

    def api_agent(self,route="",data=None,status=200,origin="http://127.0.0.1:4141"):
        r=Request("POST" if data is not None else "GET","/api/agents"+route,"127.0.0.1:4141",
                  body=json.dumps(data).encode() if data is not None else b"",origin=origin).wfile.getvalue()
        self.assertTrue(r.startswith(f"HTTP/1.0 {status} ".encode()),r[:500])
        if r.split(b"\r\n\r\n",1)[1].startswith(b"{"):
            return json.loads(r.split(b"\r\n\r\n",1)[1])

    def add(self,name,model=None,keys=None,auto=True,main=False,rag=None,enabled=True):
        value={"name":name,"model":model or self.a,"rag":rag,"instructions":"private-"+name,
               "keywords":keys or [],"enabled":enabled,"auto":auto,"context_chars":10000}
        payload={"version":agents.catalogue()["version"],"profile":value}
        if main:payload["id"]="main"
        d=self.api_agent("/save",payload)
        return d["main"]["id"] if main else d["agents"][-1]["id"]

    def run_agent(self,ids=(),mode="manual",strategy="sequential",query="research topic",budget=None,status=200,version=None):
        return self.api_agent("/run",{"version":agents.catalogue()["version"] if version is None else version,
                                    "query":query,"selected":list(ids),"mode":mode,"strategy":strategy,"token_budget":budget},status=status)

    def posts(self):
        return [c for c in self.server.calls if c[0]=="POST"]

    def prompt(self,call):
        return json.loads(call[3]["messages"][0]["content"])

    def test_empty_registry_direct_and_large_auto_pool(self):
        self.assertEqual(self.api_agent()["agents"],[])
        self.run_agent(mode="direct",status=404)
        self.add("Main",main=True)
        result=self.run_agent(mode="direct")
        self.assertEqual(result["metrics"]["model_calls"],1)
        self.assertEqual(result["steps"][0]["id"],"main")
        self.server.calls.clear()
        ids=[self.add("Agent "+str(i),model=self.b if i==13 else self.a,keys=["research topic"] if i==13 else ["unique "+str(i)]) for i in range(20)]
        result=self.run_agent(ids,mode="automatic")
        self.assertEqual(result["metrics"]["not_selected"],19)
        self.assertEqual(result["steps"][0]["id"],ids[13])
        self.assertEqual(len(self.posts()),1)
        self.assertEqual(self.posts()[0][2],"Bearer key-B")
        self.assertEqual(self.prompt(self.posts()[0])["instructions"],"private-Agent 13")
        self.assertNotIn("private-Agent 12",json.dumps(self.posts()))

    def test_no_match_tie_and_explicit_scope(self):
        self.add("Main",main=True)
        a=self.add("A",keys=["research"]);b=self.add("B",keys=["research"],model=self.b)
        c=self.add("C",keys=["research topic"],auto=False)
        d=self.add("D",keys=["research topic"],enabled=False)
        self.run_agent([a,b],mode="automatic",status=409)
        self.run_agent([c],mode="automatic",status=403)
        self.run_agent([d],mode="manual",status=409)
        self.run_agent([a,a],status=400)
        self.run_agent(["missing"],status=404)
        self.assertEqual(self.posts(),[])
        result=self.run_agent([a],mode="automatic",query="unmatched")
        self.assertEqual(result["routing"],"no-match-main")
        self.assertEqual(result["steps"][0]["id"],"main")
        self.assertEqual(len(self.posts()),1)

    def test_sequential_scoping_and_budget(self):
        a=self.add("A");b=self.add("B",model=self.b);self.add("Idle")
        result=self.run_agent([b,a])
        cs=self.posts()
        self.assertEqual([c[2] for c in cs],["Bearer key-B","Bearer key-A"])
        self.assertIsNone(self.prompt(cs[0])["previous_result"])
        self.assertEqual(self.prompt(cs[1])["previous_result"],{"agent":"B","answer":"Text from selected account"})
        self.assertEqual(result["metrics"]["known_usage"],{"prompt_tokens":20,"completion_tokens":4})
        self.server.calls.clear()
        result=self.run_agent([a,b],budget=12)
        self.assertEqual([s["status"] for s in result["steps"]],["completed","skipped"])
        self.assertEqual(len(self.posts()),1)
        self.assertTrue(result["metrics"]["budget_reached"])

    def test_parallel_actual_overlapping_inference_and_isolation(self):
        a=self.add("A");b=self.add("B",model=self.b);self.add("Idle")
        original=ai.query_model;barrier=Barrier(2,timeout=3)
        def concurrent(*args):
            barrier.wait()
            return original(*args)
        with patch.object(ai,"query_model",side_effect=concurrent):
            result=self.run_agent([a,b],strategy="parallel")
        self.assertEqual([s["id"] for s in result["steps"]],[a,b])
        self.assertTrue(all(s["status"]=="completed" for s in result["steps"]))
        self.assertEqual(len(self.posts()),2)
        self.assertTrue(all(self.prompt(c)["previous_result"] is None for c in self.posts()))
        self.run_agent([a,b],strategy="parallel",budget=10,status=400)

    def test_compass_only_selected_rag_and_no_fallback(self):
        a=self.add("Compass",rag={"id":"atlas-compass","revision":None})
        b=self.add("Other",model=self.b)
        with patch.object(atlas,"ask",wraps=atlas.ask) as call:
            result=self.run_agent([b],query="Model picker")
            call.assert_not_called()
            result=self.run_agent([a],query="Model picker")
            self.assertEqual(call.call_count,1)
            self.assertTrue(call.call_args.kwargs["retrieval_only"])
        self.assertEqual(result["steps"][0]["status"],"completed")
        p=self.prompt(self.posts()[-1])
        self.assertTrue(p["evidence"])
        self.assertIn("model ID manual",json.dumps(p,ensure_ascii=False))
        self.assertEqual(result["steps"][0]["sources"][0]["collection"],"atlas-compass")
        self.server.calls.clear()
        result=self.run_agent([a,b],query="qzzzzzzzzzz")
        self.assertEqual([s["status"] for s in result["steps"]],["failed","skipped"])
        self.assertEqual(self.posts(),[])

    def test_lifecycle_stale_model_origin_and_atomic_preflight(self):
        a=self.add("A");b=self.add("B",model=self.b)
        data=self.api_agent();version=data["version"]
        self.api_agent("/enable",{"id":a,"enabled":False,"version":version},origin="https://other.invalid",status=403)
        self.api_agent("/enable",{"id":a,"enabled":False,"version":version})
        self.run_agent([b],version=version,status=409)
        self.api_agent("/enable",{"id":a,"enabled":True,"version":agents.catalogue()["version"]})
        ai.operation("model",{"id":self.b["id"],"revision":self.b["revision"],"model":self.b["model"],"enabled":False},4141)
        self.run_agent([a,b],status=409)
        self.assertEqual(self.posts(),[])
        self.run_agent([a])
        self.assertEqual(len(self.posts()),1)
        profile=next(p.copy() for p in agents.catalogue()["agents"] if p["id"]==a);profile.pop("id");profile["instructions"]="new instructions"
        self.api_agent("/save",{"version":agents.catalogue()["version"],"id":a,"profile":profile})
        self.run_agent([a]);self.assertEqual(self.prompt(self.posts()[-1])["instructions"],"new instructions")
        self.api_agent("/delete",{"version":agents.catalogue()["version"],"id":a})
        self.run_agent([a],status=404)
        self.assertNotIn("key-A",agents.STORE.read_text())
        self.assertEqual(agents.STORE.stat().st_mode&0o077,0)

    def test_model_failure_never_reroutes_and_usage_unknown(self):
        a=self.add("A");b=self.add("B",model=self.b)
        with patch.object(ai,"query_model",side_effect=ai.AIError("fixture")) as call:
            result=self.run_agent([a,b])
            self.assertEqual(call.call_count,1)
        self.assertEqual([s["status"] for s in result["steps"]],["failed","skipped"])
        self.assertFalse(result["metrics"]["usage_complete"])
        reply={"answer":"no usage","account":"fixture","model":"test","metrics":{"model_usage":None}}
        with patch.object(ai,"query_model",return_value=reply) as call:
            result=self.run_agent([a,b],budget=100)
            self.assertEqual(call.call_count,1)
        self.assertEqual(result["steps"][1]["status"],"skipped")

if __name__=="__main__":
    unittest.main()
