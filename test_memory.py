"""Local registry/chat context tests (real loopback fixture, no live providers)."""
import json
import unittest
from unittest.mock import patch
from test_ai import RegistryHarness,service
from test_serve import Request
import memory
import ai
import agents
import atlas


class MemoryTests(RegistryHarness):
    def setUp(self):
        super().setUp()
        for module,key,value in [(memory,"STORE",self.folder/"memory"/"registry.json"),(agents,"STORE",self.folder/"agents"/"registry.json"),(atlas,"DATABASE",self.folder/"atlas.sqlite3")]:
            p=patch.object(module,key,value);p.start();self.addCleanup(p.stop)
        memory.TEMP.clear();memory.BUSY.clear();self.addCleanup(memory.TEMP.clear);self.addCleanup(memory.BUSY.clear)
        self.fixture=service();self.server=self.fixture.__enter__();self.addCleanup(self.fixture.__exit__,None,None,None)
        self.a=self.model("key-A");self.b=self.model("key-B");self.server.calls.clear()

    def model(self,key):
        a=ai.operation("save",{"name":key,"connector":"standard","endpoint":f"http://127.0.0.1:{self.server.server_port}/v1","credential":key},4141)["account"]
        return {"id":a["id"],"revision":a["revision"],"model":a["models"][0]["key"]}

    def api(self,route="",data=None,status=200,origin="http://127.0.0.1:4141"):
        r=Request("POST" if data is not None else "GET","/api/memory"+route,"127.0.0.1:4141",
                  body=json.dumps(data).encode() if data is not None else b"",origin=origin).wfile.getvalue()
        self.assertTrue(r.startswith(f"HTTP/1.0 {status} ".encode()),r[:500])
        b=r.split(b"\r\n\r\n",1)[1]
        return json.loads(b) if b.startswith(b"{") else None

    def listing(self,w="default",q=""):
        return self.api("/list",{"workspace":w,"query":q})

    def workspace(self,name):
        return self.api("/workspace",{"version":self.api()["version"],"name":name})["workspace"]["id"]

    def config(self,w="default",**overrides):
        d=self.listing(w);s=dict(d["workspace"]["settings"],**overrides)
        self.api("/workspace",{"id":w,"name":d["workspace"]["name"],"settings":s,"version":d["version"]})

    def chat(self,w="default",temp=False,title="Test chat"):
        return self.api("/chat-new",{"workspace":w,"title":title,"temporary":temp})["chat"]["id"]

    def record(self,text,w="default",scope="workspace",target=None,always=True,days=0,enabled=True):
        d=self.listing(w);self.api("/save",{"version":d["version"],"workspace":w,"record":{"text":text,"scope":scope,"target":target,"always":always,"enabled":enabled,"expires_days":days}})
        return self.listing(w)["memories"][-1]

    def ask(self,c,q,model=None,kind="ai",request=None,status=200):
        return self.api("/infer",{"chat":c,"kind":kind,"request":request or dict(model or self.a,query=q)},status=status)

    def sent(self):
        return [x for x in self.server.calls if x[0]=="POST"]

    def textsent(self):
        return self.sent()[-1][3]["messages"][0]["content"]

    def agent(self,name,model):
        d=agents.catalogue();p={"name":name,"instructions":name,"keywords":[],"model":model,"rag":None,"enabled":True,"auto":False,"context_chars":10000}
        return agents.mutate("save",{"version":d["version"],"profile":p})["agents"][-1]["id"]

    def test_monitoring_actual_selected_and_temporary_parallel(self):
        import monitoring as m
        with patch.object(m,"STORE",self.folder/".quo-vadis"/"monitoring"/"events.sqlite3"):
            c=m.defaults()
            for r in c["categories"].values():r["enabled"]=True
            m.configure(c)
            a=self.agent("A",self.a);b=self.agent("B",self.b);self.agent("Idle",self.b)
            normal=self.chat();temp=self.chat(temp=True)
            def run(chat,ids):
                return self.ask(chat,"private prompt",kind="agent",request={"version":agents.catalogue()["version"],"mode":"manual","strategy":"parallel","selected":ids,"query":"private prompt"})
            run(normal,[a,b]);d=m.dashboard()
            self.assertEqual(len(self.sent()),2)
            self.assertEqual(d["usage"]["prompt_tokens"],20)
            self.assertEqual(d["event_count"],7)
            self.assertEqual({e["target"] for e in d["events"] if e["category"]=="agent"},{a,b})
            run(temp,[a,b])
            self.assertEqual(len(self.sent()),4)
            self.assertEqual(m.dashboard()["event_count"],7)
            self.assertNotIn("private prompt",json.dumps(m.dashboard()))
            self.assertNotIn("key-A",json.dumps(m.dashboard()))

    def test_model_independent_history_and_switch(self):
        self.config(instructions="Be concise")
        self.record("Personal workspace secret")
        c=self.chat()
        r=self.ask(c,"first question")
        self.assertEqual(r["memory"]["memory_count"],1)
        self.assertIn("Be concise",self.textsent());self.assertIn("Personal workspace secret",self.textsent())
        self.ask(c,"follow up",self.b)
        self.assertEqual(self.sent()[-1][2],"Bearer key-B")
        self.assertIn("first question",self.textsent())
        history=self.api("/chat-open",{"id":c})["turns"]
        self.assertEqual(len(history),2);self.assertEqual(history[0]["actor"],"direct")
        self.assertNotIn("Bearer",memory.STORE.read_text());self.assertEqual(memory.STORE.stat().st_mode&0o077,0)
        self.config(history=False,saved=False,use_instructions=False)
        self.ask(c,"no context");self.assertEqual(self.textsent(),"no context")

    def test_workspace_global_chat_scope_and_cross_chat(self):
        a=self.chat();b=self.chat();other=self.workspace("Other");c=self.chat(other)
        self.record("scope-one",scope="chat",target=a)
        self.record("workspace-secret")
        self.record("global-secret",scope="global")
        self.ask(a,"unique zebra")
        self.assertIn("scope-one",self.textsent());self.assertNotIn("global-secret",self.textsent())
        self.config(other_chats=True,global_memory=True)
        self.ask(b,"unique zebra");self.assertIn("unique zebra",self.textsent());self.assertNotIn("scope-one",self.textsent());self.assertIn("global-secret",self.textsent())
        self.ask(c,"unique zebra");self.assertNotIn("workspace-secret",self.textsent());self.assertNotIn("scope-one",self.textsent());self.assertNotIn("global-secret",self.textsent())
        self.config(other,global_memory=True,other_chats=True)
        r=self.ask(c,"unrelated");self.assertIn("global-secret",self.textsent());self.assertNotIn("workspace-secret",self.textsent())
        d=self.listing(other);self.api("/save",{"version":d["version"],"workspace":other,"record":{"text":"bad","scope":"chat","target":a,"enabled":True,"always":True,"expires_days":0}},400)

    def test_agent_permissions_no_broadcast_and_cross_agent_opt_in(self):
        a=self.agent("A",self.a);b=self.agent("B",self.b);c=self.chat()
        self.record("private-A",scope="agent",target=a)
        self.record("private-B",scope="agent",target=b)
        self.record("shared-workspace")
        self.config(instructions="shared-instructions")
        def run(ids,q):
            return self.ask(c,q,kind="agent",request={"version":agents.catalogue()["version"],"mode":"manual","strategy":"parallel","selected":ids,"query":q})
        run([a],"actor A first question")
        self.assertEqual(len(self.sent()),1);self.assertIn("private-A",self.textsent());self.assertNotIn("private-B",self.textsent());self.assertNotIn("shared-workspace",self.textsent())
        run([b],"actor B first question")
        self.assertIn("private-B",self.textsent());self.assertNotIn("private-A",self.textsent());self.assertNotIn("actor A first question",self.textsent())
        self.config(shared_agents=[a,b],cross_agent=True)
        run([b],"actor B followup")
        self.assertIn("shared-workspace",self.textsent());self.assertIn("shared-instructions",self.textsent());self.assertIn("actor A first question",self.textsent());self.assertNotIn("private-A",self.textsent())
        self.config(shared_agents=[b],cross_agent=True)
        run([b],"actor isolated")
        self.assertNotIn("actor A first question",self.textsent())

    def test_task_context_disabled_and_fresh_temporary(self):
        temp=self.chat(temp=True)
        self.ask(temp,"fresh temporary")
        self.assertFalse(memory.STORE.exists())
        self.api("/chat-delete",{"id":temp})
        a=self.agent("A",self.a);b=self.agent("B",self.b)
        c=self.chat();self.config(task_memory=False)
        r=self.ask(c,"ordered",kind="agent",request={"version":agents.catalogue()["version"],"mode":"manual","strategy":"sequential","selected":[a,b],"query":"ordered"})
        self.assertEqual(len(r["steps"]),2)
        self.assertIsNone(json.loads(self.textsent())["previous_result"])

    def test_temporary_never_persists_or_reads_personalization(self):
        self.record("secret saved")
        self.config(instructions="secret instructions",save_mode="automatic")
        before=memory.STORE.read_bytes()
        c=self.chat(temp=True)
        self.ask(c,"temporary unique")
        self.assertEqual(self.textsent(),"temporary unique")
        r=self.ask(c,"next")
        self.assertIn("temporary unique",self.textsent());self.assertNotIn("secret saved",self.textsent());self.assertNotIn("secret instructions",self.textsent())
        self.ask(c,"ingat: temporary secret")
        self.assertEqual(memory.STORE.read_bytes(),before)
        self.assertEqual(self.listing()["chats"],[])
        self.api("/chat-delete",{"id":c});self.api("/chat-open",{"id":c},404)

    def test_approval_automatic_manual_and_proposals(self):
        c=self.chat()
        r=self.ask(c,"ingat: relevant fact")
        self.assertEqual(r["mode"],"memory");self.assertEqual(self.sent(),[])
        d=self.listing();m=d["memories"][0];self.assertEqual(m["state"],"pending")
        self.ask(c,"relevant fact");self.assertEqual(self.textsent(),"relevant fact")
        self.api("/approve",{"version":self.api()["version"],"workspace":"default","id":m["id"],"record":{"text":"approved fact","scope":"workspace","target":None,"always":True,"enabled":True,"expires_days":0}})
        self.ask(c,"hello");self.assertIn("approved fact",self.textsent())
        self.config(save_mode="automatic",capture_prefix="save:")
        self.ask(c,"save: auto fact")
        self.assertEqual(self.listing()["memories"][-1]["state"],"saved")
        t=self.api("/chat-open",{"id":c})["turns"][-1]
        self.api("/suggest",{"version":self.api()["version"],"workspace":"default","chat":c,"turn":t["id"]})
        self.assertEqual(self.listing()["memories"][-1]["state"],"pending")
        self.config(save_mode="manual")
        self.ask(c,"save: not stored",status=409)

    def test_chat_lifecycle_search_expiry_and_rag_boundary(self):
        c=self.chat(title="Find me")
        self.record("expired",days=1)
        self.record("disabled memory",enabled=False)
        self.record("other unrelated",always=False)
        with patch.object(memory,"time",return_value=memory.time()+90000):
            self.ask(c,"hello")
        self.assertNotIn("expired",self.textsent());self.assertNotIn("disabled memory",self.textsent());self.assertNotIn("other unrelated",self.textsent())
        self.assertEqual(self.listing(q="Find me")["chats"][0]["id"],c)
        self.api("/chat-archive",{"id":c,"archived":True});self.ask(c,"archived",status=409)
        self.api("/chat-archive",{"id":c,"archived":False});self.record("scope chat only",scope="chat",target=c)
        self.api("/chat-rename",{"id":c,"title":"Renamed"})
        self.assertEqual(self.listing(q="Renamed")["chats"][0]["id"],c)
        with patch.object(atlas,"ask",wraps=atlas.ask) as fn:
            r=self.ask(c,"Model picker",kind="rag",request={"id":"atlas-compass","query":"Model picker"})
            self.assertEqual(fn.call_args.args[1],"Model picker")
            self.assertIsNone(fn.call_args.kwargs["previous_query"])
        self.assertTrue(r["sources"])
        self.api("/chat-delete",{"id":c});self.api("/chat-open",{"id":c},404)
        self.assertNotIn("scope chat only",[m["text"] for m in self.listing()["memories"]])
        self.api("/workspace",{"version":self.api()["version"],"name":"bad"},403,origin="https://invalid.example")

    def test_context_budget_and_version(self):
        self.config(context_chars=1000)
        c=self.chat()
        for i in range(5):self.record("x"*350+str(i))
        r=self.ask(c,"prompt")
        self.assertLessEqual(r["memory"]["chars"],1000);self.assertLess(r["memory"]["memory_count"],5)
        self.api("/workspace",{"version":0,"name":"stale"},409)

if __name__=="__main__":unittest.main()
