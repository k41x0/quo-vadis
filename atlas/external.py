"""Bounded, read-only RAG connector client. No execution of supplied adapter code."""
from contextlib import closing
from dataclasses import dataclass
from http.client import HTTPConnection, HTTPSConnection, HTTPException
import ipaddress
import json
import os
import re
import ssl
import socket
from threading import Timer
from time import monotonic
from urllib.parse import urlsplit

from .retrieval import result_from_selection, terms

VERSION = "1.0"
MODERN = "2026-07-28"
LEGACY = ("2025-11-25", "2025-06-18")
LIMIT = 65536
OPERATIONS = ("ask", "retrieve")
FIELD = re.compile(r"[A-Za-z_][A-Za-z0-9_-]{0,63}")
POINTER = re.compile(r"(?:/[A-Za-z0-9_-][A-Za-z0-9_.-]{0,63}){1,6}")
TOOL = re.compile(r"[A-Za-z0-9_.-]{1,128}")


class ConnectorError(Exception):
    def __init__(self, message="Layanan RAG gagal atau mengembalikan format tidak sesuai.", status=502):
        super().__init__(message)
        self.status = status


def require(condition, message="Konfigurasi connector RAG tidak valid.", status=400):
    if not condition:
        raise ConnectorError(message, status)


def fields(value, required, optional=()):
    require(isinstance(value, dict) and set(required) <= value.keys()
            and value.keys() <= set(required) | set(optional))


def matches(pattern, value):
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def capabilities(value, status=400):
    require(isinstance(value, dict) and set(value) == set(OPERATIONS)
            and all(type(v) is bool for v in value.values()) and any(value.values()),
            "Connector harus mendukung ask atau retrieve.", status)
    return value


def target(endpoint, port):
    """Exact HTTPS URL and public pinned IP must be approved outside the WebUI."""
    try:
        u = urlsplit(endpoint)
        p = u.port or (443 if u.scheme == "https" else 80)
        require(not u.username and not u.password and not u.query and not u.fragment
                and u.netloc and u.path and re.fullmatch(r"/[A-Za-z0-9_./-]*", u.path)
                and not any(part in (".", "..") for part in u.path.split("/"))
                and not any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in endpoint) and "?" not in endpoint and "#" not in endpoint)
        if u.scheme == "http":
            require(u.netloc in (f"localhost:{p}", f"127.0.0.1:{p}")
                    and 1024 <= p <= 65535 and p != port, "HTTP hanya untuk layanan loopback di port lain.")
            return ("127.0.0.1", p, u.path, None, None)
        require(u.scheme == "https" and u.hostname and re.fullmatch(r"[a-zA-Z0-9.-]+", u.hostname)
                and u.netloc in (u.hostname, f"{u.hostname}:{p}") and p == 443,
                "Gunakan HTTPS port 443 dengan URL yang diizinkan operator.")
        registry = json.loads(os.environ.get("QV_RAG_REMOTE_ENDPOINTS", "{}"))
        require(isinstance(registry, dict) and endpoint in registry, "Endpoint remote belum diizinkan operator.")
        entry = registry[endpoint]
        fields(entry, ("ip",), ("token_env",))
        require(isinstance(entry["ip"], str))
        ip = ipaddress.ip_address(entry["ip"])
        require(ip.version == 4 and ip.is_global and not ip.is_multicast and not ip.is_reserved
                and not ip.is_loopback and not ip.is_link_local,
                "IP remote harus alamat publik yang diizinkan.")
        token = None
        if "token_env" in entry:
            require(matches(re.compile(r"QV_RAG_TOKEN_[A-Z0-9_]{1,64}"), entry["token_env"]))
            token = os.environ.get(entry["token_env"], "")
            require(bool(re.fullmatch(r"[A-Za-z0-9._~+/=-]{1,4096}", token)),
                    "Kredensial connector belum tersedia pada server.")
        return (u.hostname, p, u.path, str(ip), token)
    except (ValueError, TypeError, KeyError, RecursionError):
        raise ConnectorError("Alamat atau konfigurasi jaringan connector tidak valid.", 400) from None


class PinnedHTTPS(HTTPSConnection):
    def __init__(self, host, port, ip, timeout):
        super().__init__(host, port, timeout=timeout, context=ssl.create_default_context())
        create = self._create_connection
        self._create_connection = lambda address, *a, **kw: create((ip, address[1]), *a, **kw)


def decode(raw):
    return json.loads(raw.decode("utf-8"), parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def response_payload(response, rpc_id, deadline):
    """Bounded JSON or request-scoped SSE; stop after matching JSON-RPC result."""
    ctype = response.getheader("Content-Type", "").split(";")[0].strip().lower()
    if ctype == "application/json":
        raw = response.read(LIMIT + 1)
        if len(raw) > LIMIT:
            raise ValueError("Oversized response")
        return decode(raw)
    if ctype != "text/event-stream" or rpc_id is None:
        raise ValueError("Unsupported response")
    count, event = 0, []
    while monotonic() < deadline:
        line = response.readline(LIMIT - count + 1)
        count += len(line)
        if count > LIMIT or not line:
            raise ValueError("Incomplete or oversized SSE")
        line = line.rstrip(b"\r\n")
        if line.startswith(b"data:"):
            event.append(line[5:].lstrip(b" "))
        elif not line and event:
            data = decode(b"\n".join(event))
            event = []
            if isinstance(data, dict) and data.get("id") == rpc_id:
                return data
            # Never execute server-initiated requests (sampling, elicitation, tools).
            if not isinstance(data, dict) or ("id" in data and "method" in data):
                raise ValueError("Unsupported server request")
    raise ValueError("Response deadline")


class Transport:
    def __init__(self, endpoint, port):
        self.address = target(endpoint, port)
        self.deadline = monotonic() + 15

    def request(self, payload=None, headers=None, rpc_id=None, method="POST", empty=False):
        host, port, path, ip, token = self.address
        remaining = self.deadline - monotonic()
        if remaining <= 0:
            raise ConnectorError()
        timeout = min(remaining, 6)
        conn = PinnedHTTPS(host, port, ip, timeout) if ip else HTTPConnection(host, port, timeout=timeout)
        h = {"Content-Type": "application/json", "Accept": "application/json"}
        h.update(headers or {})
        if token:
            h["Authorization"] = "Bearer " + token
        try:
            with closing(conn):
                conn.connect()
                sock = conn.sock
                def expire():
                    try:
                        sock.shutdown(socket.SHUT_RDWR)
                    except OSError:
                        pass
                timer = Timer(max(0, self.deadline - monotonic()), expire)
                timer.daemon = True
                timer.start()
                try:
                    conn.request(method, path, json.dumps(payload, ensure_ascii=True) if payload is not None else None, h)
                    with closing(conn.getresponse()) as response:
                        if empty and response.status in (200, 202, 204, 405) and method == "DELETE":
                            return None, None
                        if empty and response.status == 202:
                            return None, None
                        if response.status != 200 or empty:
                            raise ValueError("HTTP error")
                        data = response_payload(response, rpc_id, self.deadline)
                        if monotonic() > self.deadline:
                            raise ValueError("Response deadline")
                        return data, response.getheader("Mcp-Session-Id")
                finally:
                    timer.cancel()
        except (OSError, HTTPException, ValueError, KeyError, TypeError, RecursionError):
            raise ConnectorError() from None


class MCP:
    def __init__(self, transport, version):
        self.transport, self.version, self.session, self.seq = transport, version, None, 0

    def rpc(self, method, params, notification=False):
        self.seq += 1
        headers = {"Accept": "application/json, text/event-stream",
                   "MCP-Protocol-Version": self.version, "Mcp-Method": method}
        if self.session:
            headers["Mcp-Session-Id"] = self.session
        params = dict(params)
        if self.version == MODERN:
            params["_meta"] = {"io.modelcontextprotocol/protocolVersion": self.version,
                               "io.modelcontextprotocol/clientCapabilities": {},
                               "io.modelcontextprotocol/clientInfo": {"name": "quo-vadis", "version": VERSION}}
            if method == "tools/call":
                headers["Mcp-Name"] = params["name"]
        body = {"jsonrpc": "2.0", "method": method, "params": params}
        if not notification:
            body["id"] = self.seq
        result, session = self.transport.request(body, headers, rpc_id=None if notification else self.seq,
                                                 empty=notification)
        if notification:
            return None
        require(isinstance(result, dict) and result.get("jsonrpc") == "2.0"
                and type(result.get("id")) is int and result["id"] == self.seq
                and "error" not in result and isinstance(result.get("result"), dict),
                "MCP gagal atau versi/format tidak sesuai.", 502)
        if method == "initialize":
            require(session is None or matches(re.compile(r"[!-~]{1,256}"), session),
                    "ID sesi MCP tidak valid.", 502)
            self.session = session
        return result["result"]

    def __enter__(self):
        if self.version != MODERN:
            try:
                result = self.rpc("initialize", {"protocolVersion": self.version, "capabilities": {},
                                                  "clientInfo": {"name": "quo-vadis", "version": VERSION}})
                require(result.get("protocolVersion") == self.version and isinstance(result.get("capabilities"), dict)
                        and "tools" in result["capabilities"], "Versi/kemampuan MCP tidak cocok.", 502)
                self.rpc("notifications/initialized", {}, notification=True)
            except ConnectorError:
                self.__exit__()
                raise
        return self

    def __exit__(self, *args):
        if self.session:
            try:
                self.transport.request(headers={"MCP-Protocol-Version": self.version,
                                                "Mcp-Session-Id": self.session},
                                       method="DELETE", empty=True)
            except ConnectorError:
                pass

    def verify_tools(self, names):
        found, cursor = {}, None
        for _ in range(5):
            result = self.rpc("tools/list", {"cursor": cursor} if cursor else {})
            require(isinstance(result.get("tools"), list), "Daftar tool MCP tidak valid.", 502)
            for tool in result["tools"]:
                if isinstance(tool, dict) and isinstance(tool.get("name"), str) and tool["name"] in names:
                    schema = tool.get("inputSchema")
                    annotations = tool.get("annotations")
                    # Hints are not security proofs. Only explicitly selected, read-only tools are accepted.
                    require(isinstance(annotations, dict) and annotations.get("readOnlyHint") is True
                            and isinstance(schema, dict) and schema.get("type") == "object"
                            and isinstance(schema.get("properties"), dict)
                            and isinstance(schema["properties"].get("query"), dict)
                            and schema["properties"]["query"].get("type") == "string"
                            and isinstance(schema.get("required", []), list)
                            and all(v in ("query",) for v in schema.get("required", [])),
                            "Tool MCP harus read-only dan menerima query string.", 422)
                    found[tool["name"]] = True
            cursor = result.get("nextCursor")
            if set(found) == set(names):
                return
            if not cursor:
                break
            require(isinstance(cursor, str) and len(cursor) <= 512, "Cursor MCP tidak valid.", 502)
        raise ConnectorError("Tool MCP yang dipilih tidak ditemukan.", 422)

    def call(self, name, query):
        result = self.rpc("tools/call", {"name": name, "arguments": {"query": query}})
        require(result.get("isError", False) is False, "Tool MCP gagal.", 502)
        if "structuredContent" in result:
            return result["structuredContent"]
        content = result.get("content")
        require(isinstance(content, list) and len(content) == 1 and isinstance(content[0], dict)
                and content[0].get("type") == "text" and isinstance(content[0].get("text"), str),
                "Tool MCP belum mengembalikan JSON RAG.", 502)
        try:
            return decode(content[0]["text"].encode("utf-8"))
        except (ValueError, UnicodeError, RecursionError):
            raise ConnectorError() from None


def prepare(value, endpoint, port):
    """Validate and discover before writing a new immutable profile."""
    require(isinstance(value, dict))
    kind = value.get("type")
    transport = Transport(endpoint, port)
    if kind == "rest":
        fields(value, ("type",))
        data, _ = transport.request({"version": VERSION, "operation": "capabilities"})
        require(isinstance(data, dict) and data.get("version") == VERSION, "Versi REST RAG tidak cocok.", 422)
        return {"type": kind, "version": VERSION, "capabilities": capabilities(data.get("capabilities"), 422)}
    if kind == "mcp":
        fields(value, ("type", "protocol", "tools"))
        protocol, names = value["protocol"], value["tools"]
        require(protocol in (MODERN, *LEGACY) and isinstance(names, dict) and bool(names)
                and names.keys() <= set(OPERATIONS) and all(matches(TOOL, n) for n in names.values())
                and len(set(names.values())) == len(names))
        with MCP(transport, protocol) as mcp:
            mcp.verify_tools(set(names.values()))
        return {"type": kind, "protocol": protocol, "tools": names,
                "capabilities": {op: op in names for op in OPERATIONS}}
    if kind == "adapter":
        fields(value, ("type", "operations"))
        ops = value["operations"]
        require(isinstance(ops, dict) and bool(ops) and ops.keys() <= set(OPERATIONS))
        for op, spec in ops.items():
            needed = ("query_field", "sources", "title", "evidence") if op == "retrieve" else (
                "query_field", "sources", "answer")
            fields(spec, needed, ("budget_field",) if op == "retrieve" else ("title",))
            require(matches(FIELD, spec["query_field"]))
            if "budget_field" in spec:
                require(matches(FIELD, spec["budget_field"]) and spec["budget_field"] != spec["query_field"])
            require(all(matches(POINTER, v) for k, v in spec.items() if k not in ("query_field", "budget_field")))
        # No arbitrary test query on registration; actual response is validated on first use.
        return {"type": kind, "operations": ops, "capabilities": {op: op in ops for op in OPERATIONS}}
    raise ConnectorError("Pilih REST, MCP atau custom adapter.", 400)


def summary(config):
    return {key: config[key] for key in ("type", "version", "protocol", "capabilities") if key in config}


def pointer(data, path):
    for segment in path.lstrip("/").split("/"):
        if not isinstance(data, dict) or segment not in data:
            raise ConnectorError("Field respons adapter tidak ditemukan.", 502)
        data = data[segment]
    return data


def adapt(data, spec, op):
    sources = pointer(data, spec["sources"])
    require(isinstance(sources, list), "Sumber adapter tidak valid.", 502)
    if op == "ask":
        return {"answer": pointer(data, spec["answer"]),
                "sources": [pointer(s, spec["title"]) for s in sources] if "title" in spec else sources}
    return {"sources": [{"title": pointer(s, spec["title"]), "evidence": pointer(s, spec["evidence"])}
                        for s in sources]}


@dataclass(frozen=True)
class Evidence:
    title: str
    blocks: tuple
    @property
    def heading(self):
        return terms(self.title)
    def source(self):
        return {"title": self.title, "evidence": self.blocks[0]}


def string(value, limit, required=True):
    require(isinstance(value, str) and len(value) <= limit and (not required or bool(value.strip()))
            and "\x00" not in value, "Format bukti atau jawaban layanan tidak valid.", 502)
    try:
        value.encode("utf-8")
    except UnicodeError:
        raise ConnectorError() from None
    return value.strip()


def ask(config, endpoint, port, query, budget, retrieval_only=False, external_mode=None):
    caps = config["capabilities"]
    if external_mode is not None and external_mode not in OPERATIONS:
        raise ConnectorError("Mode External RAG tidak valid.", 400)
    if retrieval_only and external_mode not in (None, "retrieve"):
        raise ConnectorError("Endpoint retrieval tidak boleh menghasilkan jawaban.", 400)
    op = "retrieve" if retrieval_only else (external_mode or ("retrieve" if caps["retrieve"] else "ask"))
    require(caps[op], "Connector tidak mendukung operasi ini.", 422)
    transport = Transport(endpoint, port)
    kind = config["type"]
    if kind == "rest":
        body = {"version": VERSION, "operation": op, "query": query}
        if op == "retrieve":
            body["context_budget_chars"] = budget
        data, _ = transport.request(body)
        require(isinstance(data, dict) and data.get("version") == VERSION, "Versi respons REST tidak cocok.", 502)
    elif kind == "mcp":
        with MCP(transport, config["protocol"]) as mcp:
            # Revalidate the exact selected tool, not arbitrary tools from the service.
            name = config["tools"][op]
            mcp.verify_tools({name})
            data = mcp.call(name, query)
    elif kind == "adapter":
        spec = config["operations"][op]
        body = {spec["query_field"]: query}
        if "budget_field" in spec:
            body[spec["budget_field"]] = budget
        data, _ = transport.request(body)
        data = adapt(data, spec, op)
    else:
        raise ConnectorError()
    require(isinstance(data, dict) and isinstance(data.get("sources"), list)
            and len(data["sources"]) <= 20, "Sumber connector tidak valid.", 502)
    if op == "ask":
        answer = string(data.get("answer"), 12000, False)
        sources = [{"title": string(s, 500)} for s in data["sources"]]
        return {"mode": "service" if answer and sources else "insufficient",
                "answer": answer if answer and sources else "Layanan belum memberikan cukup bukti.",
                "sources": sources if answer and sources else []}
    pages = []
    for source in data["sources"]:
        require(isinstance(source, dict), "Bukti retrieval tidak valid.", 502)
        pages.append(Evidence(string(source.get("title"), 500), (string(source.get("evidence"), 2000),)))
    # Apply the same local context cap and optional cited generation as Atlas-managed RAG.
    result = result_from_selection(query, query, pages, True, {}, budget, retrieval_only)
    result["metrics"]["external_model_usage"] = None  # Service-side usage is not observable.
    return result
