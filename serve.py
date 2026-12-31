"""Serve Quo Vadis and Atlas Compass on loopback."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryFile
from urllib.parse import urlsplit

import atlas
import ai
import agents
import memory
import monitoring

ROOT = Path(__file__).resolve().parent
PUBLIC = ROOT / "public"
ASSETS = {"/": "index.html", "/index.html": "index.html", "/app.js": "app.js",
          "/ai.js": "ai.js", "/agents.js": "agents.js", "/memory.js": "memory.js", "/rooms.js": "rooms.js", "/rooms.css": "rooms.css",
          "/bookshelf.png": "bookshelf.png", "/atlas-cover.png": "atlas-cover.png",
          "/bookshelf-mobile.png": "bookshelf-mobile.png",
          "/computer.png": "computer.png", "/agent.png": "agent.png",
          "/style.css": "style.css", "/office.png": "office.png", "/icon.svg": "icon.svg"}
MODULE_ASSETS = {"/atlas/ui.js": ROOT / "atlas/ui.js", "/tools/desktop.js": ROOT / "tools/desktop.js"}
MIME = {".html": "text/html; charset=utf-8", ".css": "text/css", ".js": "text/javascript",
        ".svg": "image/svg+xml", ".png": "image/png"}
IMPORT_ROUTES = {"/api/rags/inspect", "/api/rags/save"}
AI_ROUTES = {"/api/ai/"+name for name in ("save","update","delete","refresh","chat","login","disconnect","model")}
AGENT_ROUTES = {"/api/agents/"+name for name in ("save","delete","enable","run")}
MEMORY_ROUTES = {"/api/memory/"+name for name in ("list","workspace","workspace-delete","chat-new","chat-open","chat-delete","chat-archive","chat-rename","save","approve","delete","suggest","infer")}
MONITOR_ROUTES = {"/api/monitoring/"+name for name in ("settings","sample","ack","clear")}
RAG_ROUTES = IMPORT_ROUTES | {"/api/rags/delete", "/api/rags/ask", "/api/rags/retrieve", "/api/atlas-compass"}


class LocalUI(BaseHTTPRequestHandler):
    def allowed(self):
        port = self.server.server_port
        return self.headers.get("Host") in {f"127.0.0.1:{port}", f"localhost:{port}"}

    def log_request(self, code="-", size="-"):
        # OAuth callback query contains a short-lived authorization code; never log it.
        if getattr(self, "path", "").split("?")[0] == "/auth/callback":
            self.log_message("OAuth callback %s", str(code))
            return
        super().log_request(code, size)

    def reply(self, code, data, mime):
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                         "frame-ancestors 'none'; object-src 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(data)

    def json_reply(self, data, status=200):
        self.reply(status, json.dumps(data).encode(), "application/json")

    def do_GET(self):
        if not self.allowed():
            return self.send_error(403)
        if self.path == "/api/monitoring":
            try:
                return self.json_reply(monitoring.dashboard())
            except monitoring.ERRORS:
                return self.json_reply({"error":"Penyimpanan monitoring tidak tersedia."},503)
        if self.path == "/api/memory":
            try:
                return self.json_reply(memory.catalogue())
            except (ai.AIError, OSError, ValueError, TypeError, KeyError):
                return self.json_reply({"error": "Registry memory tidak tersedia."}, 503)
        if self.path == "/api/agents":
            try:
                return self.json_reply(agents.catalogue())
            except (ai.AIError, OSError, ValueError, TypeError, KeyError):
                return self.json_reply({"error": "Registry agent tidak tersedia."}, 503)
        if self.path == "/api/ai":
            try:
                return self.json_reply(ai.catalogue())
            except (ai.AIError, OSError, ValueError, TypeError, KeyError):
                return self.json_reply({"error": "Penyimpanan AI tidak tersedia."}, 503)
        if self.path.split("?")[0] == "/auth/callback":
            if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
                return self.send_error(403)
            try:
                ai.oauth.callback(urlsplit(self.path).query, self.server.server_port)
                status, msg = 200, "Akun ChatGPT tersambung. Pilih model dari katalog AI."
            except (ai.AIError, OSError, ValueError, TypeError, KeyError):
                status, msg = 400, "Login tidak selesai. Periksa izin penggunaan paket atau coba sambungkan kembali."
            return self.reply(status, ('<!doctype html><meta charset="utf-8"><title>Quo Vadis</title><h1>'+msg+
                              '</h1><p><a href="/#main-agent">Kembali ke Quo Vadis</a></p>').encode(), "text/html; charset=utf-8")
        if self.path in {"/api/rags/format.md", "/api/rags/connectors.md"}:
            try:
                guide = atlas.retrieval.read_source("docs/external-rag.md" if self.path.endswith("connectors.md") else "docs/format-rag.md")
                return self.reply(200, guide, "text/plain; charset=utf-8")
            except (OSError, ValueError):
                return self.json_reply({"error": "Panduan format tidak tersedia."}, 503)
        if self.path == "/api/rags/template.zip":
            try:
                return self.reply(200, atlas.package.example_zip(), "application/zip")
            except OSError:
                return self.json_reply({"error": "Contoh paket tidak tersedia."}, 503)
        if self.path == "/api/rags":
            try:
                return self.json_reply({"items": atlas.catalogue()})
            except (sqlite3.Error, OSError, ValueError, KeyError, TypeError):
                return self.json_reply({"error": "Daftar RAG belum bisa dibaca."}, 503)
        route = self.path.split("?")[0]
        if route in MODULE_ASSETS:
            return self.reply(200, MODULE_ASSETS[route].read_bytes(), MIME[".js"])
        name = ASSETS.get(route)
        if not name:
            return self.send_error(404)
        path = PUBLIC / name
        self.reply(200, path.read_bytes(), MIME[path.suffix])

    def do_POST(self):
        if self.path not in RAG_ROUTES | AI_ROUTES | AGENT_ROUTES | MEMORY_ROUTES | MONITOR_ROUTES:
            return self.send_error(404)
        if not self.allowed() or self.headers.get("Origin") != "http://" + self.headers["Host"]:
            return self.send_error(403)
        mime = self.headers.get_content_type()
        importing = self.path in IMPORT_ROUTES
        if mime != "application/json" and not (importing and mime == "application/zip"):
            return self.send_error(415)
        try:
            size = int(self.headers.get("Content-Length", 0))
            request_limit = 65536 if self.path in AGENT_ROUTES | MEMORY_ROUTES | MONITOR_ROUTES else 16384 if self.path in AI_ROUTES or self.path in {"/api/rags/ask", "/api/rags/retrieve", "/api/atlas-compass"} else 4096
            if size <= 0 or (not importing and size > request_limit):
                return self.json_reply({"error": "Periksa ukuran permintaan."}, 400)
            if mime == "application/zip":
                # Legacy ZIP edit headers must not silently create a new collection.
                if self.path == "/api/rags/save" and ("X-Atlas-Id" in self.headers or
                                                       "X-Atlas-Revision" in self.headers):
                    return self.json_reply({"error": "RAG yang terdaftar tidak dapat diedit."}, 403)
                # ZIP needs seekable input. Keep only one transfer chunk in RAM.
                with TemporaryFile() as upload:
                    while size:
                        chunk = self.rfile.read(min(size, 256 * 1024))
                        if not chunk:
                            raise ValueError
                        upload.write(chunk)
                        size -= len(chunk)
                    upload.seek(0)
                    data = {"kind": "package", "archive": upload}
                    return self.handle_rag(data)
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError
        except (ValueError, RecursionError, OverflowError):
            return self.json_reply({"error": "Format data tidak valid."}, 400)
        except OSError:
            return self.json_reply({"error": "Periksa ruang penyimpanan sementara."}, 503)
        if self.path in MONITOR_ROUTES:
            try:
                return self.json_reply(monitoring.operation(self.path.rsplit("/",1)[-1],data))
            except monitoring.MonitoringError as error:
                return self.json_reply({"error":str(error)},400)
            except monitoring.ERRORS + (OverflowError,RecursionError):
                return self.json_reply({"error":"Penyimpanan monitoring tidak tersedia."},503)
        if self.path in MEMORY_ROUTES:
            try:
                return self.json_reply(memory.operation(self.path.rsplit("/",1)[-1],data,self.server.server_port))
            except (ai.AIError, atlas.AtlasError, atlas.external.ConnectorError) as error:
                return self.json_reply({"error":str(error)},error.status)
            except (OSError,sqlite3.Error,ValueError,KeyError,TypeError,AttributeError,IndexError,RecursionError):
                return self.json_reply({"error":"Konfigurasi, penyimpanan atau respons memory tidak valid."},502)
        if self.path in AGENT_ROUTES:
            try:
                return self.json_reply(agents.operation(self.path.rsplit("/", 1)[-1], data, self.server.server_port))
            except (ai.AIError, atlas.AtlasError) as error:
                return self.json_reply({"error": str(error)}, error.status)
            except (OSError, sqlite3.Error, ValueError, KeyError, TypeError, AttributeError, IndexError, RecursionError):
                return self.json_reply({"error": "Konfigurasi atau respons agent tidak valid."}, 502)
        if self.path in AI_ROUTES:
            return self.handle_ai(data)
        self.handle_rag(data)

    def handle_ai(self, data):
        try:
            result=ai.operation(self.path.rsplit("/",1)[-1], data, self.server.server_port)
        except ai.AIError as error:
            return self.json_reply({"error":str(error)},error.status)
        except (OSError,ValueError,KeyError,TypeError,AttributeError,IndexError,RecursionError):
            return self.json_reply({"error":"Konfigurasi atau respons layanan AI tidak valid."},502)
        self.json_reply(result)

    def handle_rag(self, data):
        try:
            port = self.server.server_port
            if self.path == "/api/rags/inspect":
                result = atlas.inspect_package(data.get("archive"))
            elif self.path == "/api/rags/save":
                result = {"id": atlas.save(data, port), "items": atlas.catalogue()}
            elif self.path == "/api/rags/delete":
                atlas.remove(data.get("id"), data.get("revision"))
                result = {"items": atlas.catalogue()}
            else:
                query = atlas.text(data.get("query"), 500, "pertanyaan")
                # Keep the original Compass URL for existing local clients.
                ident = data.get("id")
                if self.path == "/api/atlas-compass":
                    builtin = atlas.compass_config()
                    if not builtin:
                        raise atlas.AtlasError("Atlas Compass tidak terpasang.", 404)
                    ident = builtin["id"]
                previous = atlas.text(data["previous_query"], 500, "pertanyaan sebelumnya") if "previous_query" in data else None
                result = atlas.ask(ident, query, port, data.get("revision"), previous_query=previous,
                                   budget=data.get("context_budget_chars", atlas.MAX_CONTEXT_CHARS),
                                   external_mode=data.get("external_mode"),
                                   retrieval_only=self.path == "/api/rags/retrieve")
        except atlas.package.InvalidPackage as error:
            return self.json_reply({"error": str(error)}, 400)
        except (atlas.AtlasError, atlas.external.ConnectorError) as error:
            return self.json_reply({"error": str(error)}, error.status)
        except (sqlite3.Error, OSError, ValueError, KeyError, TypeError):
            return self.json_reply({"error": "Sumber RAG atau penyimpanan lokal tidak tersedia."}, 503)
        self.json_reply(result)


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 4141), LocalUI) as server, monitoring.scheduler():
        print("Quo Vadis  http://127.0.0.1:4141", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
