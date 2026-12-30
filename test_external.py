"""End-to-end mock services over real loopback HTTP, with isolated Atlas storage."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import shutil
import ssl
import subprocess
from time import monotonic, sleep
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

import atlas
from atlas import external
from test_serve import Request


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, payload, status=200, headers=None, sse=False):
        raw = json.dumps(payload).encode() if payload is not None else b""
        if sse:
            raw = b": test\n\ndata: " + raw + b"\n\n"
        self.send_response(status)
        self.send_header("Content-Type", "text/event-stream" if sse else "application/json")
        self.send_header("Content-Length", str(len(raw)))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(raw)

    def do_DELETE(self):
        self.server.calls.append(("DELETE", self.path, dict(self.headers), None))
        self.reply(None, 204)

    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.calls.append(("POST", self.path, dict(self.headers), payload))
        if self.path == "/redirect":
            return self.reply({}, 302, {"Location": "http://127.0.0.1:4141/"})
        if self.path == "/slow":
            sleep(0.3)
            try:
                return self.reply({"version":"1.0","sources":[]})
            except OSError:
                return
        if self.path == "/oversize":
            return self.reply({"junk": "a"*66000})
        if self.path == "/adapter":
            return self.reply({"result":{"hits":[{"name":"Dokumen eksternal","text":"Stok Zephyr 842 unit."}],
                                         "response":"Stok Zephyr 842 unit."}})
        if self.path.startswith("/mcp"):
            method = payload["method"]
            if method == "initialize":
                return self.reply({"jsonrpc":"2.0", "id":payload["id"], "result":{
                    "protocolVersion":payload["params"]["protocolVersion"],"capabilities":{"tools":{}},
                    "serverInfo":{"name":"fixture","version":"1"}}}, headers={"Mcp-Session-Id":"test-session"})
            if method == "notifications/initialized":
                return self.reply(None, 202)
            if method == "tools/list":
                result = {"tools":[{"name":name, "annotations":{"readOnlyHint":name != "delete"},
                                     "inputSchema":{"type":"object","properties":{"query":{"type":"string"}},
                                                    "required":["query"]}} for name in ("search","answer","delete")]}
            else:
                result = {"structuredContent":{"sources":[{"title":"MCP evidence","evidence":"Stok Zephyr 942 unit."}]}}
                if payload["params"]["name"] == "answer":
                    result = {"content":[{"type":"text","text":json.dumps({"answer":"Stok Zephyr 942 unit.","sources":["MCP reference"]})}]}
                if self.path == "/mcp-error":
                    result = {"isError":True}
            return self.reply({"jsonrpc":"2.0","id":payload["id"],"result":result},sse=self.path == "/mcp-sse")
        if payload["operation"] == "capabilities":
            return self.reply({"version":"1.0","capabilities":{"ask":self.path != "/retrieve-only",
                                                                 "retrieve":self.path != "/ask-only"}})
        if self.path == "/empty":
            result = {"version":"1.0","sources":[]}
            if payload["operation"] == "ask":
                result["answer"] = ""
            return self.reply(result)
        if payload["operation"] == "ask":
            return self.reply({"version":"1.0","answer":"Stok Zephyr 742 unit.","sources":["REST reference"]})
        if self.path == "/invalid":
            return self.reply({"version":"1.0","sources":[{"title":"Missing evidence"}]})
        if self.path == "/huge-evidence":
            return self.reply({"version":"1.0","sources":[{"title":"Long","evidence":"x"*1000}]})
        return self.reply({"version":"1.0","sources":[{"title":"REST evidence","evidence":"Stok Zephyr 742 unit."}]})


@contextmanager
def service(tls=None):
    with ThreadingHTTPServer(("127.0.0.1", 0), Fixture) as server:
        server.calls = []
        if tls:
            server.socket = tls.wrap_socket(server.socket, server_side=True)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join()


class ExternalIntegration(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        db = patch.object(atlas, "DATABASE", Path(tmp.name)/"atlas.sqlite3")
        db.start()
        self.addCleanup(db.stop)
        env = patch.dict(os.environ, {"QV_COMPASS_MODEL":"", "QV_RAG_REMOTE_ENDPOINTS":"{}"})
        env.start()
        self.addCleanup(env.stop)

    def api(self, route="", data=None, status=200):
        resp = Request("POST" if data is not None else "GET", "/api/rags"+route, "127.0.0.1:4141",
                       body=json.dumps(data).encode()).wfile.getvalue()
        self.assertTrue(resp.startswith(f"HTTP/1.0 {status} ".encode()), resp[:300])
        return json.loads(resp.split(b"\r\n\r\n",1)[1])

    def save(self, server, path, connector, name="Uji", status=200):
        return self.api("/save", {"name":name,"kind":"service","category":"external",
                                  "endpoint":f"http://127.0.0.1:{server.server_port}{path}",
                                  "connector":connector}, status)

    def test_native_rest_modes_and_no_edit(self):
        with service() as server:
            saved = self.save(server, "/native", {"type":"rest"})
            ident = saved["id"]
            self.assertEqual(saved["items"][1]["capabilities"], {"ask":True,"retrieve":True})
            query = {"id":ident, "query":"Stok Zephyr?", "previous_query":"PRIVATE_HISTORY"}
            with patch("atlas.retrieval.generate") as generate:
                result = self.api("/retrieve", query)
                generate.assert_not_called()
            self.assertEqual(result["mode"], "retrieval")
            self.assertIn("742", result["sources"][0]["evidence"])
            self.assertNotIn("answer", result)
            self.assertIsNone(result["metrics"]["external_model_usage"])
            self.assertEqual(self.api("/ask", query)["mode"], "extract")
            self.assertEqual(self.api("/ask", dict(query,external_mode="ask"))["mode"], "service")
            self.api("/retrieve", dict(query,external_mode="ask"),400)
            self.assertNotIn("PRIVATE_HISTORY",str(server.calls))
            self.assertEqual(server.calls[0][3], {"version":"1.0","operation":"capabilities"})
            self.api("/save", {"id":ident,"kind":"service","connector":{"type":"rest"}},403)
            count = len(server.calls)
            self.api("/delete", {"id":ident})
            self.assertEqual(len(server.calls), count)
            self.api("/ask",query,404)
            self.assertNotIn(ident, str(self.api()))

    def test_provider_boundary_and_compass_baseline(self):
        # A valid independent provider response is a contract result, not an
        # Atlas retrieval-quality benchmark. No provider-side relevance check
        # or replacement evidence from Compass is attempted.
        with service() as server:
            native = self.save(server, "/native", {"type":"rest"}, "Opaque provider")["id"]
            empty = self.save(server, "/empty", {"type":"rest"}, "Empty provider")["id"]
            invalid = self.save(server, "/invalid", {"type":"rest"}, "Invalid provider")["id"]
            question = "Arsitektur Quo Vadis"
            builtin = self.api()["items"][0]["id"]
            with patch("atlas.retrieval.generate") as model:
                before = len(server.calls)
                baseline = self.api("/retrieve", {"id":builtin,"query":question})
                self.assertEqual(len(server.calls), before)
                self.assertEqual(baseline["mode"], "retrieval")
                self.assertEqual(baseline["sources"][0]["path"], "docs/architecture.md")

                external_result = self.api("/retrieve", {"id":native,"query":question})
                self.assertEqual(external_result["mode"], "retrieval")
                self.assertEqual(external_result["sources"][0]["evidence"], "Stok Zephyr 742 unit.")
                self.assertEqual(external_result["sources"][0]["title"], "REST evidence")
                self.assertIsNone(external_result["metrics"]["external_model_usage"])
                self.assertEqual(len(server.calls), before + 1)

                for route, options in (("/retrieve", {}), ("/ask", {"external_mode":"ask"})):
                    result = self.api(route, dict(id=empty, query=question, **options))
                    self.assertEqual(result["mode"], "insufficient")
                    self.assertEqual(result["sources"], [])
                self.api("/retrieve", {"id":invalid,"query":question}, 502)
                self.assertEqual([c[1] for c in server.calls[before:]],
                                 ["/native", "/empty", "/empty", "/invalid"])

                # The independent provider failure cannot change Compass.
                after = self.api("/retrieve", {"id":builtin,"query":question})
                self.assertEqual(after["sources"], baseline["sources"])
                self.assertEqual(after["snapshot_sha256"], baseline["snapshot_sha256"])
                self.assertEqual(len(server.calls), before + 4)
                model.assert_not_called()

    def test_single_capability_and_budget(self):
        with service() as server:
            a = self.save(server,"/ask-only",{"type":"rest"},"A")["id"]
            b = self.save(server,"/retrieve-only",{"type":"rest"},"B")["id"]
            c = self.save(server,"/huge-evidence",{"type":"rest"},"C")["id"]
            self.api("/retrieve",{"id":a,"query":"stok"},422)
            self.api("/ask",{"id":b,"query":"stok","external_mode":"ask"},422)
            self.assertEqual(self.api("/ask",{"id":b,"query":"stok"})["mode"],"extract")
            self.assertEqual(self.api("/retrieve",{"id":c,"query":"stok","context_budget_chars":500})["mode"],"insufficient")

    def test_native_invalid_redirect_oversize(self):
        with service() as server:
            for path in ("/redirect","/oversize"):
                self.save(server,path,{"type":"rest"},status=502)
            self.assertEqual(len(self.api()["items"]),1)
            ident = self.save(server,"/invalid",{"type":"rest"})["id"]
            self.api("/retrieve",{"id":ident,"query":"stok"},502)
            self.assertEqual([x[1] for x in server.calls].count("/"),0)

    def test_mcp_modern_and_legacy_sse(self):
        with service() as server:
            for i, protocol in enumerate((external.MODERN,*external.LEGACY)):
                with self.subTest(protocol=protocol):
                    ident = self.save(server,"/mcp-sse",{"type":"mcp","protocol":protocol,
                        "tools":{"retrieve":"search","ask":"answer"}},str(i))["id"]
                    q = {"id":ident,"query":"stok"}
                    self.assertIn("942",self.api("/retrieve",q)["sources"][0]["evidence"])
                    self.assertEqual(self.api("/ask",dict(q,external_mode="ask"))["mode"],"service")
            calls = [c for c in server.calls if c[0] == "POST"]
            modern = [c for c in calls if c[2].get("MCP-Protocol-Version") == external.MODERN]
            self.assertTrue(modern)
            self.assertTrue(all(c[3]["params"]["_meta"]["io.modelcontextprotocol/protocolVersion"] == external.MODERN for c in modern))
            self.assertTrue(any(c[0]=="DELETE" and c[2].get("Mcp-Session-Id")=="test-session" for c in server.calls))
            self.assertFalse(any(c[3]["method"]=="tools/call" and c[3]["params"]["name"]=="delete" for c in calls))

    def test_mcp_readonly_allowlist_and_error(self):
        with service() as server:
            self.save(server,"/mcp",{"type":"mcp","protocol":external.MODERN,"tools":{"ask":"delete"}},status=422)
            self.save(server,"/mcp",{"type":"mcp","protocol":external.MODERN,"tools":{"ask":"unknown"}},status=422)
            ident = self.save(server,"/mcp-error",{"type":"mcp","protocol":external.MODERN,"tools":{"retrieve":"search"}})["id"]
            self.api("/retrieve",{"id":ident,"query":"stok"},502)

    def test_custom_mapping_and_validation(self):
        cfg = {"type":"adapter","operations":{
            "retrieve":{"query_field":"question","budget_field":"budget","sources":"/result/hits","title":"/name","evidence":"/text"},
            "ask":{"query_field":"question","sources":"/result/hits","title":"/name","answer":"/result/response"}}}
        with service() as server:
            ident = self.save(server,"/adapter",cfg)["id"]
            self.assertFalse(server.calls)  # no query at registration
            self.assertIn("842",self.api("/retrieve",{"id":ident,"query":"stok","context_budget_chars":800})["sources"][0]["evidence"])
            self.assertEqual(server.calls[-1][3],{"question":"stok","budget":800})
            self.assertIn("842",self.api("/ask",{"id":ident,"query":"stok","external_mode":"ask"})["answer"])
            invalid = {"type":"adapter","operations":{"retrieve":{"query_field":"q","sources":"/hits","title":"/name","evidence":"eval()" }}}
            self.save(server,"/adapter",invalid,"bad",400)
            wrong = {"type":"adapter","operations":{"retrieve":{"query_field":"q","sources":"/unknown","title":"/name","evidence":"/text"}}}
            other = self.save(server,"/adapter",wrong,"wrong")["id"]
            self.api("/retrieve",{"id":other,"query":"stok"},502)

    def test_remote_policy_no_dns_redirect_or_secrets(self):
        url = "https://rag.example.com/rag"
        for address in ("http://192.168.1.2:9000/rag","http://127.0.0.1:4141/rag",
                        "http://localhost:9000/rag?token=x",url,"https://user@rag.example.com/rag"):
            with self.assertRaises(external.ConnectorError):
                external.target(address,4141)
        for ip in ("127.0.0.1","169.254.169.254","10.0.0.1","224.0.0.1","::1","::ffff:8.8.8.8"):
            with patch.dict(os.environ,{"QV_RAG_REMOTE_ENDPOINTS":json.dumps({url:{"ip":ip}})}):
                with self.assertRaises(external.ConnectorError):
                    external.target(url,4141)
        with patch.dict(os.environ,{"QV_RAG_REMOTE_ENDPOINTS":json.dumps({url:{"ip":"8.8.8.8","token_env":"QV_RAG_TOKEN_TEST"}}),
                                   "QV_RAG_TOKEN_TEST":"fake-secret"}):
            self.assertEqual(external.target(url,4141),("rag.example.com",443,"/rag","8.8.8.8","fake-secret"))
            self.assertEqual(external.Transport(url,4141).address[3],"8.8.8.8")
            self.assertEqual(external.target(url,4141)[0],"rag.example.com")

    @unittest.skipUnless(shutil.which("openssl"), "OpenSSL not installed for TLS fixture")
    def test_tls_pin_and_bearer_binding(self):
        with TemporaryDirectory() as tmp:
            cert, key = Path(tmp)/"cert.pem", Path(tmp)/"key.pem"
            subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1",
                            "-subj","/CN=rag.example.com","-addext","subjectAltName=DNS:rag.example.com",
                            "-keyout",str(key),"-out",str(cert)], check=True, capture_output=True)
            server_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            server_ctx.load_cert_chain(cert,key)
            client_ctx = ssl.create_default_context(cafile=str(cert))
            with service(server_ctx) as server:
                # Test seam only: bypass public IP policy for the local TLS fixture.
                # Actual target policy is independently tested above.
                address=("rag.example.com",server.server_port,"/native","127.0.0.1","fixture-token")
                with patch("atlas.external.target",return_value=address), patch(
                        "atlas.external.ssl.create_default_context",return_value=client_ctx):
                    url="https://rag.example.com/native"
                    config=external.prepare({"type":"rest"},url,4141)
                    self.assertTrue(config["capabilities"]["retrieve"])
                    self.assertNotIn("fixture-token",json.dumps(config))
                    self.assertEqual(server.calls[-1][2]["Authorization"],"Bearer fixture-token")
                    self.assertTrue(server.calls[-1][2]["Host"].startswith("rag.example.com"))
                    wrong=("wrong.example.com",server.server_port,"/native","127.0.0.1","fixture-token")
                    with patch("atlas.external.target",return_value=wrong):
                        with self.assertRaises(external.ConnectorError):
                            external.prepare({"type":"rest"},url,4141)
                    self.assertEqual(len(server.calls),1) # no HTTP request after TLS hostname mismatch.

    def test_deadline_and_unavailable_service(self):
        with service() as server:
            url=f"http://127.0.0.1:{server.server_port}/slow"
            transport=external.Transport(url,4141)
            transport.deadline=monotonic()+0.08
            with self.assertRaises(external.ConnectorError):
                transport.request({"query":"slow"})
            ident=self.save(server,"/native",{"type":"rest"})["id"]
        self.api("/retrieve",{"id":ident,"query":"stok"},502)

    def test_retrieval_only_never_calls_model_and_answer_mode_does_not_regenerate(self):
        with service() as server:
            ident=self.save(server,"/native",{"type":"rest"})["id"]
            q={"id":ident,"query":"stok"}
            with patch.dict(os.environ,{"QV_COMPASS_MODEL":"fixture"}), patch(
                    "atlas.retrieval.generate",return_value="Stok 742 unit. [1]") as model:
                self.api("/retrieve",q)
                self.api("/ask",dict(q,external_mode="ask"))
                model.assert_not_called()
                result=self.api("/ask",q)
                self.assertEqual(result["mode"],"model")
                self.assertIn("742",model.call_args.args[2][0].blocks[0])
                model.assert_called_once()

    def test_no_private_configuration_in_saved_profiles(self):
        with service() as server:
            self.save(server,"/adapter",{"type":"adapter","operations":{
                "ask":{"question":"invalid","query_field":"q","answer":"/x","sources":"/y"}}},status=400)
            self.assertEqual(len(self.api()["items"]),1)
            self.save(server,"/adapter",{"type":"adapter","operations":{
                "ask":{"query_field":"q","answer":"/result/response","sources":"/result/hits","title":"/name"}}})
            self.assertEqual(len(self.api()["items"]),2)
            self.assertNotIn("operations",str(self.api()))

    def test_connector_isolation_across_catalogue_and_local_knowledge(self):
        with service() as first, service() as second:
            a=self.save(first,"/native",{"type":"rest"},"Native")["id"]
            b=self.save(second,"/mcp",{"type":"mcp","protocol":external.MODERN,
                        "tools":{"retrieve":"search"}},"MCP")["id"]
            before=len(second.calls)
            self.assertIn("742",self.api("/retrieve",{"id":a,"query":"stok"})["sources"][0]["evidence"])
            self.assertEqual(len(second.calls),before)
            before=len(first.calls)
            self.assertIn("942",self.api("/retrieve",{"id":b,"query":"stok"})["sources"][0]["evidence"])
            self.assertEqual(len(first.calls),before)
            before=(len(first.calls),len(second.calls))
            compass=self.api()["items"][0]["id"]
            self.api("/retrieve",{"id":compass,"query":"Stok Zephyr"})
            self.api("/delete",{"id":a})
            self.assertEqual((len(first.calls),len(second.calls)),before)
            self.assertIn(b,{item["id"] for item in self.api()["items"]})
