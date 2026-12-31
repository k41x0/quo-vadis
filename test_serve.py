"""Run locally with python3 -B -m unittest -v. No network or data checkout needed."""
from io import BytesIO
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from serve import ASSETS, MODULE_ASSETS, LocalUI, PUBLIC


class Request(LocalUI):
    """Pass a single HTTP request through the handler without opening a socket."""
    def __init__(self, method, path, host, body=b"", origin="http://127.0.0.1:4141",
                 mime="application/json", extra_headers=""):
        self.server = SimpleNamespace(server_port=4141)
        self.client_address = ("127.0.0.1", 0)
        self.rfile = BytesIO((f"{method} {path} HTTP/1.0\r\nHost: {host}\r\nOrigin: {origin}\r\n"
                              f"Content-Type: {mime}\r\nContent-Length: {len(body)}\r\n{extra_headers}\r\n").encode()+body)
        self.wfile = BytesIO()
        self.handle_one_request()

    def log_message(self, *args):
        pass


class LocalWorkspace(unittest.TestCase):
    def request(self, path, status, method="GET", host="127.0.0.1:4141", **kwargs):
        response = Request(method, path, host, **kwargs).wfile.getvalue()
        self.assertTrue(response.startswith(f"HTTP/1.0 {status} ".encode()), path)
        return response.split(b"\r\n\r\n", 1)[1]

    def test_static_assets(self):
        self.assertEqual(set(ASSETS.values()), {p.name for p in PUBLIC.iterdir()})
        for route, path in MODULE_ASSETS.items():
            self.assertEqual(self.request(route, 200), path.read_bytes())
        for route, name in ASSETS.items():
            self.assertEqual(self.request(route, 200), (PUBLIC / name).read_bytes())
        self.assertEqual(self.request("/api/rags/connectors.md", 200),
                         (PUBLIC.parent/"docs/external-rag.md").read_bytes())
        self.assertEqual(self.request("/api/rags/format.md", 200),
                         (PUBLIC.parent/"docs/format-rag.md").read_bytes())
        self.assertEqual(json.loads((PUBLIC.parent / 'vercel.json').read_text())['outputDirectory'],
                         PUBLIC.name)

    def test_no_legacy_endpoints(self):
        for path in ("/api/atlas", "/api/atlas/profile"):
            for method in ("GET", "POST"):
                self.request(path, 404, method)

    def test_private_files_are_not_served(self):
        for path in ("/serve.py", "/../README.md", "/docs/panduan.md", "/atlas/package.py",
                     "/atlas/atlas-compass/manifest.json", "/tools/README.md", "/.quo-vadis/atlas.sqlite3"):
            self.request(path, 404)
        self.request("/", 403, host="example.org")

    def test_default_guide(self):
        html = self.request("/", 200).decode()
        self.assertIn("Panduan", html)
        self.assertIn("Tanya Atlas Compass", html)
        for path in ("/", "/rooms.js", "/app.js"):
            self.assertNotRegex(self.request(path, 200).decode(), r"(?i)atlas[ -]seo|index41|indexnow|/api/atlas(?!-compass)")

    def test_tools_room_unavailable(self):
        html = self.request("/", 200).decode()
        room = html.split('<section id="computer"', 1)[1].split('</section>', 1)[0]
        self.assertIn("UNDER CONSTRUCTION", room)
        self.assertNotIn("<button", room)
        self.assertNotIn('id="programs"', room)
        self.assertNotIn("$('#programs')", self.request("/tools/desktop.js", 200).decode())
        self.assertIn('id="cat" data-open="monitor"', html)
        self.assertIn("panels.monitor=showMonitor", self.request("/tools/desktop.js", 200).decode())
        for path in ("/api/tools", "/api/tools/run", "/api/tools/import"):
            self.request(path, 404)
            self.request(path, 404, "POST", body=b"{}")

    @patch.dict("os.environ", QV_COMPASS_MODEL="")
    def test_compass_api(self):
        path = "/api/atlas-compass"
        body = b'{"query":"Bagaimana arsitektur Quo Vadis?"}'
        reply = json.loads(self.request(path, 200, "POST", body=body))
        self.assertEqual(reply["mode"], "extract")
        self.assertEqual(reply["sources"][0]["path"], "docs/architecture.md")
        self.request(path, 404)
        self.request(path, 403, "POST", body=body, host="example.org")
        self.request(path, 403, "POST", body=body, origin="http://example.org")
        self.request(path, 415, "POST", body=body, mime="text/plain")
        for invalid in (b"", b"[]", b"{", b'{"query":0}', b'{"query":" "}',
                        json.dumps({"query": "a"*501}).encode(), b"x"*4097):
            self.request(path, 400, "POST", body=invalid)
        with patch("atlas.retrieval.load_index", side_effect=OSError):
            self.request(path, 503, "POST", body=body)

    @patch.dict("os.environ", QV_COMPASS_MODEL="test")
    def test_retrieve_compass_handler_does_not_call_model(self):
        path = "/api/rags/retrieve"
        body = json.dumps({"id":"atlas-compass","query":"Apa itu Atlas Compass?"}).encode()
        with patch("atlas.retrieval.generate") as model:
            result = json.loads(self.request(path, 200, "POST", body=body))
            self.assertEqual(result["mode"], "retrieval")
            self.assertNotIn("answer", result)
            self.assertEqual(result["sources"][0]["path"], "atlas/atlas-compass/README.md")
            model.assert_not_called()
        self.request(path, 403, "POST", body=body, origin="http://other")
        self.request(path, 403, "POST", body=body, host="example.org")
        self.request(path, 415, "POST", body=body, mime="text/plain")
        self.request(path, 404)


if __name__ == "__main__":
    unittest.main()
