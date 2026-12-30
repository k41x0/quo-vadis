"""Model connection tests use isolated storage and loopback/fake official provider responses."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit, urlencode
from time import time
import json
import os
import unittest
import ssl
import subprocess

import ai
from test_serve import Request


class ModelFixture(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def reply(self,value,status=200):
        b=json.dumps(value).encode()
        self.send_response(status);self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(b)));self.end_headers();self.wfile.write(b)
    def do_GET(self):
        auth=self.headers.get("Authorization");self.server.calls.append(("GET",self.path,auth,None))
        if self.path=="/v1/models":
            if auth=="Bearer denied":return self.reply({},401)
            return self.reply({"data":[{"id":"model-internal-A" if auth=="Bearer key-A" else "model-internal-B",
                                        "display_name":"Discovered model"}]})
        if self.path=="/custom/catalog":
            return self.reply({"items":[{"slug":"custom-internal","title":"Custom discovered"}]})
        if self.path=="/redirect/models":
            self.send_response(302);self.send_header("Location","http://127.0.0.1:1/");self.end_headers();return
        return self.reply({},404)
    def do_POST(self):
        d=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.calls.append(("POST",self.path,self.headers.get("Authorization"),d))
        if self.path=="/v1/chat/completions":
            return self.reply({"choices":[{"message":{"content":"Text from selected account"}}],
                               "usage":{"prompt_tokens":10,"completion_tokens":2}})
        if self.path=="/custom/generate":
            return self.reply({"result":{"reply":"Custom text"}})
        return self.reply({},404)


@contextmanager
def service(tls=None):
    with ThreadingHTTPServer(("127.0.0.1",0),ModelFixture) as s:
        s.calls=[]
        if tls:s.socket=tls.wrap_socket(s.socket,server_side=True)
        t=Thread(target=s.serve_forever,daemon=True);t.start()
        try:yield s
        finally:s.shutdown();t.join()


class RegistryHarness(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        p=patch.object(ai,"STORE",self.folder/"ai"/"accounts.json");p.start();self.addCleanup(p.stop)
        p=patch.dict(os.environ,{"QV_AI_REMOTE_ENDPOINTS":"{}"});p.start();self.addCleanup(p.stop)
        ai.oauth.PENDING.clear();self.addCleanup(ai.oauth.PENDING.clear)
    def api(self,route="",data=None,status=200,host="127.0.0.1:4141",origin="http://127.0.0.1:4141"):
        method="POST" if data is not None else "GET"
        r=Request(method,"/api/ai"+route,host,body=json.dumps(data).encode() if data is not None else b"",origin=origin).wfile.getvalue()
        self.assertTrue(r.startswith(f"HTTP/1.0 {status} ".encode()),r[:400])
        return json.loads(r.split(b"\r\n\r\n",1)[1])
    def save(self,s,name,key):
        return self.api("/save",{"name":name,"connector":"standard","endpoint":f"http://127.0.0.1:{s.server_port}/v1","credential":key})["account"]
    def chat(self,a,status=200,model=None):
        return self.api("/chat",{"id":a["id"],"revision":a["revision"],"model":model or a["models"][0]["key"],"query":"Test"},status)


class AIRegistry(RegistryHarness):
    def test_dynamic_accounts_isolation_and_lifecycle(self):
        with service() as s:
            self.assertEqual(self.api()["accounts"],[])
            a=self.save(s,"Account A","key-A");b=self.save(s,"Account B","key-B")
            self.assertNotEqual(a["id"],b["id"])
            self.assertNotEqual(a["models"][0]["key"],b["models"][0]["key"])
            self.assertNotIn("key-A",json.dumps(self.api()))
            self.assertNotIn("model-internal",json.dumps(self.api()))
            if os.name=="posix":
                self.assertEqual(ai.STORE.stat().st_mode&0o777,0o600)
                self.assertEqual(ai.STORE.parent.stat().st_mode&0o777,0o700)
            self.chat(a);self.chat(b)
            self.assertEqual([c[2] for c in s.calls[-2:]],["Bearer key-A","Bearer key-B"])
            self.assertEqual([c[3]["model"] for c in s.calls[-2:]],["model-internal-A","model-internal-B"])
            count=len(s.calls)
            self.chat(a,422,model=b["models"][0]["key"]);self.chat(a,422,model="model-internal-A")
            self.assertEqual(len(s.calls),count)
            a=self.api("/model",{"id":a["id"],"revision":a["revision"],"model":a["models"][0]["key"],"enabled":False})["account"]
            self.chat(a,422)
            a=self.api("/refresh",{"id":a["id"],"revision":a["revision"]})["account"]
            self.assertFalse(a["models"][0]["enabled"])
            a=self.api("/model",{"id":a["id"],"revision":a["revision"],"model":a["models"][0]["key"],"enabled":True})["account"]
            self.chat(a)
            prior=a
            a=self.api("/update",{"id":a["id"],"revision":a["revision"],"name":"Rotated","credential":"key-C"})["account"]
            self.chat(prior,409);self.chat(a)
            self.assertEqual(s.calls[-1][2],"Bearer key-C")
            before=len(s.calls)
            self.api("/delete",{"id":a["id"],"revision":a["revision"]})
            self.chat(a,404);self.assertEqual(len(s.calls),before)
            self.chat(b);self.assertEqual(s.calls[-1][2],"Bearer key-B")
    def test_custom_adapter_requires_discovery(self):
        with service() as s:
            endpoint=f"http://127.0.0.1:{s.server_port}/custom"
            m={"list_path":"/catalog","models":"/items","id":"/slug","name":"/title",
               "chat_path":"/generate","model_field":"modelRef","prompt_field":"question","answer":"/result/reply"}
            p={"name":"Custom","connector":"custom","endpoint":endpoint,"mapping":m}
            a=self.api("/save",p)["account"]
            self.assertEqual(a["models"][0]["name"],"Custom discovered")
            self.assertEqual(self.chat(a)["answer"],"Custom text")
            self.assertEqual(s.calls[-1][3],{"modelRef":"custom-internal","question":"Test"})
            self.api("/save",dict(p,mapping=dict(m,list_path="/../catalog")),400)
            self.api("/save",dict(p,mapping=dict(m,models="/unknown")),502)
            self.api("/save",dict(p,model_id="manual"),400)
    def test_network_rejection_and_no_overwrite(self):
        with service() as s:
            a=self.save(s,"Saved","key-A")
            for endpoint in ("http://192.168.1.2:9000/v1","http://127.0.0.1:4141/v1",
                             "https://unknown.example/v1","http://localhost:9000/../v1",
                             f"http://127.0.0.1:{s.server_port}/v1?token=x"):
                self.api("/save",{"name":"Denied","connector":"standard","endpoint":endpoint},400)
            self.api("/save",{"name":"Redirect","connector":"standard","endpoint":f"http://127.0.0.1:{s.server_port}/redirect"},502)
            self.api("/update",{"id":a["id"],"revision":a["revision"],"name":"Denied","credential":"denied"},401)
            self.chat(a);self.assertEqual(s.calls[-1][2],"Bearer key-A")
            self.assertEqual(len(self.api()["accounts"]),1)
            raw=Request("POST","/api/ai/delete","127.0.0.1:4141",origin="https://unknown.example",body=b"{}").wfile.getvalue()
            self.assertTrue(raw.startswith(b"HTTP/1.0 403"))
            raw=Request("GET","/api/ai","evil.example").wfile.getvalue()
            self.assertTrue(raw.startswith(b"HTTP/1.0 403"))
    @unittest.skipUnless(__import__("shutil").which("openssl"),"OpenSSL unavailable")
    def test_remote_tls_and_public_pin_policy(self):
        cert=self.folder/"cert.pem";key=self.folder/"key.pem";host="ai-fixture.test";url=f"https://{host}/v1"
        subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1","-subj","/CN="+host,
                        "-addext","subjectAltName=DNS:"+host,"-keyout",str(key),"-out",str(cert)],check=True,capture_output=True)
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.load_cert_chain(cert,key)
        client=ssl.create_default_context(cafile=str(cert))
        with service(ctx) as s:
            with patch.dict(os.environ,{"QV_AI_REMOTE_ENDPOINTS":json.dumps({url:"127.0.0.1"})}):
                self.api("/save",{"name":"Denied","connector":"standard","endpoint":url},400)
            original=ai.base_target
            with patch.dict(os.environ,{"QV_AI_REMOTE_ENDPOINTS":json.dumps({url:"8.8.8.8"})}):
                self.assertEqual(original(url,4141),(host,443,"/v1","8.8.8.8"))
                def route(base,port,official=False):
                    real=original(base,port,official)
                    return (host,s.server_port,real[2],"127.0.0.1") # isolated TLS fixture only
                with patch.object(ai,"base_target",route),patch("atlas.external.ssl.create_default_context",return_value=client):
                    a=self.api("/save",{"name":"TLS","connector":"standard","endpoint":url,"credential":"key-A"})["account"]
                    self.chat(a)
                    self.assertEqual(s.calls[-1][2],"Bearer key-A")
                with patch.object(ai,"base_target",return_value=("wrong.test",s.server_port,"/v1","127.0.0.1")),patch("atlas.external.ssl.create_default_context",return_value=client):
                    self.chat(a,502)
    def test_responses_stream_requires_terminal_success(self):
        from io import BytesIO
        def event(data):return b"data: "+json.dumps(data).encode()+b"\n\n"
        delta=event({"type":"response.output_text.delta","delta":"Hello"})
        complete=event({"type":"response.completed","response":{"usage":{"input_tokens":3,"output_tokens":1}}})
        result=ai.response_stream(BytesIO(delta+complete))
        self.assertEqual(result["answer"],"Hello")
        self.assertEqual(result["usage"]["input_tokens"],3)
        for terminal in (b"",event({"type":"response.failed"}),event({"type":"response.incomplete"})):
            with self.assertRaises(ai.AIError):ai.response_stream(BytesIO(delta+terminal))

    def test_native_adapters_use_fixed_protocols(self):
        calls=[]
        def fake(base,path,port,method="GET",payload=None,headers=None,official=False,stream=False):
            calls.append((base,path,payload,headers,official))
            if base==ai.NATIVE["openai"]:
                return {"data":[{"id":"openai-x"}]} if method=="GET" else {"choices":[{"message":{"content":"openAI"}}]}
            if base==ai.NATIVE["anthropic"]:
                return {"data":[{"id":"claude-x","display_name":"Claude demo"}]} if method=="GET" else {"content":[{"type":"text","text":"Claude"}]}
            return {"models":[{"name":"models/gem-x","displayName":"Gem","supportedGenerationMethods":["generateContent"]},
                              {"name":"models/embed","supportedGenerationMethods":["embedContent"]}]} if method=="GET" else {"candidates":[{"content":{"parts":[{"text":"Gemini"}]}}]}
        with patch.object(ai,"request",fake):
            for kind in ("openai","anthropic","gemini"):
                a=self.api("/save",{"name":kind,"connector":kind,"credential":"key-"+kind})["account"]
                self.assertEqual(len(a["models"]),1);self.chat(a)
        self.assertEqual([x[1] for x in calls],["/models","/chat/completions","/models","/messages","/models","/models/gem-x:generateContent"])
        self.assertTrue(all(x[4] for x in calls))
        self.assertEqual(calls[3][3]["x-api-key"],"key-anthropic")
        self.assertEqual(calls[5][3]["x-goog-api-key"],"key-gemini")


@unittest.skipUnless(ai.oauth.available(),"Install requirements-ai-login.txt")
class OAuthTests(RegistryHarness):
    # Exercise OAuth without authenticating any real user.
    def test_official_login_signed_identity_multi_account_refresh_and_revoke(self):
        import jwt
        from cryptography.hazmat.primitives.asymmetric import rsa
        from jwt.algorithms import RSAAlgorithm
        key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        jwk=json.loads(RSAAlgorithm.to_jwk(key.public_key()));jwk.update(kid="test-key",use="sig",alg="RS256")
        calls=[];identity={"sub":"User-A","nonce":"","client":"oaiapp_A","scope":ai.oauth.SCOPES}
        def fake(base,path,port,method="GET",payload=None,headers=None,official=False,stream=False,form=False,empty=False):
            calls.append((base,path,payload,headers,official,stream))
            if path=="/.well-known/openid-configuration":
                return {"issuer":ai.oauth.AUTH,"jwks_uri":ai.oauth.AUTH+"/jwks","revocation_endpoint":ai.oauth.AUTH+"/revoke"}
            if path=="/jwks":return {"keys":[jwk]}
            if path=="/revoke":return {}
            if path=="/api/accounts/oauth/token":
                t={"token_type":"Bearer","access_token":"fresh-"+identity["sub"],"refresh_token":"rotate-"+identity["sub"],"expires_in":3600,"scope":identity["scope"]}
                if payload["grant_type"]=="authorization_code":
                    t["id_token"]=jwt.encode({"iss":ai.oauth.AUTH,"aud":identity["client"],"sub":identity["sub"],
                                               "email":"same@example.test","nonce":identity["nonce"],"exp":int(time())+60},key,algorithm="RS256",headers={"kid":"test-key"})
                return t
            if path=="/models":
                return {"models":[{"visibility":"list","slug":"opaque-provider-model","display_name":"Chat model"},
                                  {"visibility":"hidden","slug":"hidden-model","display_name":"Hidden"}]}
            if path=="/responses":
                self.assertTrue(stream);self.assertEqual(payload["store"],False);self.assertEqual(payload["stream"],True)
                return {"answer":"ChatGPT fixture","usage":{"input_tokens":1,"output_tokens":2}}
            raise AssertionError(path)
        def begin(data={}):
            link=self.api("/login",data)["authorize_url"];params=parse_qs(urlsplit(link).query)
            identity["nonce"]=params["nonce"][0]
            return params
        def callback(params,status=200,client=None,state=None):
            q={"code":"fixture-code","state":state or params["state"][0]}
            if client:q["client_id"]=client
            r=Request("GET","/auth/callback?"+urlencode(q),"127.0.0.1:4141").wfile.getvalue()
            self.assertTrue(r.startswith(f"HTTP/1.0 {status} ".encode()),r[:300])
            self.assertNotIn(b"fixture-code",r)
        with patch.object(ai.oauth,"request",fake),patch.object(ai,"request",fake):
            p=begin();self.assertEqual(p["client_id"],["dynamic_agent_client"])
            self.assertEqual(p["code_challenge_method"],["S256"])
            callback(p,400,client=identity["client"],state="wrong")
            callback(p,client=identity["client"])
            a=self.api()["accounts"][0];self.assertEqual(len(a["models"]),1)
            callback(p,400,client=identity["client"]) # One-time callback
            identity.update(sub="User-B",client="oaiapp_B")
            p=begin();callback(p,client=identity["client"])
            b=self.api()["accounts"][1]
            self.chat(a);self.chat(b)
            self.assertEqual(calls[-2][3]["Authorization"],"Bearer fresh-User-A")
            self.assertEqual(calls[-1][3]["Authorization"],"Bearer fresh-User-B")
            self.assertNotIn("fresh-User",json.dumps(self.api()))
            self.assertNotIn("opaque-provider-model",json.dumps(self.api()))
            # Attempt to replace A with another verified identity: reject.
            identity.update(sub="User-B",client="oaiapp_A")
            p=begin({"id":a["id"]});self.assertEqual(p["client_id"],["oaiapp_A"])
            callback(p,400);self.chat(a)
            self.assertEqual(calls[-1][3]["Authorization"],"Bearer fresh-User-A")
            # Correct identity but invalid nonce: reject.
            identity.update(sub="User-A")
            p=begin({"id":a["id"]});identity["nonce"]="wrong-nonce";callback(p,400)
            # Valid returning account.
            p=begin({"id":a["id"]});callback(p)
            a=self.api()["accounts"][0]
            data=ai.read_store();data["accounts"][0]["tokens"]["expires_at"]=0;ai.write_store(data)
            self.chat(a);self.assertEqual(calls[-2][2]["grant_type"],"refresh_token")
            out=self.api("/disconnect",{"id":a["id"],"revision":a["revision"]})
            self.assertTrue(out["revocation_confirmed"]);self.assertNotIn("tokens",ai.read_store()["accounts"][0])
            self.chat(b);self.assertEqual(calls[-1][3]["Authorization"],"Bearer fresh-User-B")
            # API credentials were never exposed in catalogue.
            self.assertNotIn("rotate-",json.dumps(self.api()))
            identity.update(sub="User-C",client="oaiapp_C",scope="openid profile")
            p=begin();callback(p,400,client=identity["client"])
            self.assertEqual(len(self.api()["accounts"]),2)


if __name__=="__main__":
    unittest.main()
