"""Local, account-scoped model registry. It is not an autonomous agent runtime."""
from contextlib import closing
from http.client import HTTPConnection, HTTPSConnection, HTTPException
from pathlib import Path
from threading import RLock, Timer
from time import time
from urllib.parse import urlsplit, urlencode
from uuid import uuid4
from tempfile import NamedTemporaryFile
import ipaddress
import json
import os
import re
import socket
import stat

from atlas.external import PinnedHTTPS
import monitoring

STORE = Path(__file__).resolve().parents[1] / ".quo-vadis" / "ai" / "accounts.json"
LOCK = RLock()
LIMIT = 2 * 1024 * 1024
NATIVE = {"openai": "https://api.openai.com/v1",
          "anthropic": "https://api.anthropic.com/v1",
          "gemini": "https://generativelanguage.googleapis.com/v1beta",
          "chatgpt": "https://api.openai.com/v1"}
KINDS = set(NATIVE) | {"standard", "custom"}
FIELD = re.compile(r"[A-Za-z_][A-Za-z0-9_-]{0,63}")
PATH = re.compile(r"/[A-Za-z0-9_./-]+")
POINTER = re.compile(r"(?:/[A-Za-z0-9_-][A-Za-z0-9_.-]{0,63}){1,6}")
KEY = re.compile(r"[ -~]{1,8192}")


class AIError(ValueError):
    def __init__(self, message="Respons AI tidak valid atau layanan tidak tersedia.", status=502):
        super().__init__(message)
        self.status = status


def require(ok, message="Konfigurasi AI tidak valid.", status=400):
    if not ok:
        raise AIError(message, status)


def fields(value, required, optional=()):
    require(isinstance(value, dict) and set(required) <= set(value) <= set(required) | set(optional))


def string(value, limit=240):
    require(isinstance(value, str) and 0 < len(value) <= limit and value == value.strip()
            and not re.search(r"[\x00-\x1f\x7f\ud800-\udfff]", value))
    return value


def secret(value):
    require(isinstance(value, str) and KEY.fullmatch(value) and value == value.strip(),
            "Kredensial tidak valid.")
    return value


def safe_path(value):
    require(isinstance(value, str) and len(value) <= 240 and PATH.fullmatch(value)
            and not any(p in (".", "..", "") for p in value[1:].split("/")))
    return value


def safe_dir():
    folder = STORE.parent
    folder.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(not folder.parent.is_symlink(), "Penyimpanan AI tidak aman.", 503)
    folder.mkdir(mode=0o700, exist_ok=True)
    info = folder.lstat()
    require(stat.S_ISDIR(info.st_mode) and not stat.S_ISLNK(info.st_mode)
            and (os.name != "posix" or (info.st_uid == os.getuid() and info.st_mode & 0o077 == 0)),
            "Direktori AI harus dimiliki pengguna dan bersifat privat.", 503)
    return folder


def read_store():
    if not STORE.exists() and not STORE.is_symlink():
        return {"host_id": "urn:uuid:" + str(uuid4()), "accounts": []}
    safe_dir()
    fd = os.open(STORE, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    with os.fdopen(fd, "rb") as f:
        info = os.fstat(f.fileno())
        require(stat.S_ISREG(info.st_mode) and (os.name != "posix" or
                (info.st_uid == os.getuid() and info.st_mode & 0o077 == 0)),
                "File konfigurasi AI harus privat.", 503)
        data = json.load(f)
    return data


def write_store(data):
    folder = safe_dir()
    require(not STORE.is_symlink(), "Penyimpanan AI tidak aman.", 503)
    temporary = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=folder, delete=False) as f:
            temporary = Path(f.name)
            if os.name == "posix":
                os.fchmod(f.fileno(), 0o600)
            json.dump(data, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temporary, STORE)
    finally:
        if temporary and temporary.exists():
            temporary.unlink()


def account(data, ident):
    found = next((a for a in data["accounts"] if a["id"] == ident), None)
    require(found is not None, "Akun AI tidak ditemukan.", 404)
    return found


def public(a):
    return {"id": a["id"], "name": a["name"], "connector": a["connector"],
            "endpoint": a["base"], "auth": a["auth"], "connected": a["connected"],
            "email": a.get("email"), "revision": a["revision"], "mapping": a.get("mapping"),
            "models": [{"key": m["key"], "name": m["name"], "enabled": m.get("enabled",True)} for m in a["models"]]}


def catalogue():
    with LOCK:
        return {"accounts": [public(a) for a in read_store()["accounts"]],
                "login_available": oauth.available()}


def base_target(base, port, official=False):
    """Only fixed native hosts or operator-pinned remote base URLs; loopback is explicit."""
    string(base, 512)
    u = urlsplit(base)
    try:
        p = u.port or (443 if u.scheme == "https" else 80)
        require(not u.username and not u.password and not u.query and not u.fragment
                and not any(c.isspace() for c in base) and "?" not in base and "#" not in base
                and (not u.path or safe_path(u.path)))
    except (ValueError, TypeError):
        raise AIError("Endpoint AI tidak valid.", 400) from None
    if u.scheme == "http":
        require(not official and u.netloc in (f"localhost:{p}", f"127.0.0.1:{p}")
                and 1024 <= p <= 65535 and p != port,
                "HTTP hanya untuk loopback di port lain.")
        return "127.0.0.1", p, u.path, None
    require(u.scheme == "https" and p == 443 and u.hostname
            and u.netloc in (u.hostname, f"{u.hostname}:443")
            and re.fullmatch(r"[A-Za-z0-9.-]+", u.hostname),
            "Gunakan HTTPS port 443 untuk provider remote.")
    if official:
        require(base in set(NATIVE.values()) | {"https://auth.openai.com"}, "Host native tidak valid.")
        return u.hostname, p, u.path, None
    try:
        allowed = json.loads(os.environ.get("QV_AI_REMOTE_ENDPOINTS", "{}"))
        ip = ipaddress.ip_address(allowed[base])
        require(ip.version == 4 and ip.is_global and not ip.is_multicast and not ip.is_reserved
                and not ip.is_loopback and not ip.is_link_local)
    except (KeyError, ValueError, TypeError):
        raise AIError("Endpoint AI remote harus disetujui operator dengan IP publik.", 400) from None
    return u.hostname, p, u.path, str(ip)


def response_stream(resp):
    """Only text deltas; require successful terminal event. Never execute model/tool output."""
    parts = []
    used = 0
    events = []
    for line in iter(lambda: resp.readline(LIMIT + 1), b""):
        used += len(line)
        require(used <= LIMIT, "Respons AI terlalu besar.", 502)
        line = line.rstrip(b"\r\n")
        if line.startswith(b"data:"):
            events.append(line[5:].lstrip())
        elif not line and events:
            event = json.loads(b"\n".join(events))
            events = []
            require(isinstance(event, dict), status=502)
            typ = event.get("type")
            if typ == "response.output_text.delta":
                require(isinstance(event.get("delta"), str), status=502)
                parts.append(event["delta"])
            elif typ == "response.completed":
                return {"answer": "".join(parts), "usage": event.get("response", {}).get("usage")}
            elif typ in ("response.failed", "response.incomplete", "error"):
                raise AIError("Inferensi ChatGPT tidak selesai. Periksa izin atau batas penggunaan.")
    raise AIError("Stream AI terputus sebelum selesai.")


def request(base, path, port, method="GET", payload=None, headers=None, official=False, stream=False, form=False, empty=False):
    """No redirects, bounded responses and time; never report upstream raw error bodies."""
    host, p, prefix, pin = base_target(base, port, official)
    conn = PinnedHTTPS(host, p, pin, 15) if pin else (
        HTTPSConnection(host, p, timeout=15) if base.startswith("https:") else HTTPConnection(host, p, timeout=15))
    h = {"Accept": "text/event-stream" if stream else "application/json"}
    h.update(headers or {})
    body = None
    if payload is not None:
        h["Content-Type"] = "application/x-www-form-urlencoded" if form else "application/json"
        body = (urlencode(payload) if form else json.dumps(payload, ensure_ascii=False)).encode()
    timer = None
    try:
        with closing(conn):
            conn.connect()
            sock = conn.sock
            def stop():
                try:
                    sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
            timer = Timer(60, stop)
            timer.daemon = True
            timer.start()
            conn.request(method, prefix+path, body, headers=h)
            resp = conn.getresponse()
            if resp.status == 401 or resp.status == 403:
                raise AIError("Akun AI tidak terotorisasi; sambungkan kembali.", 401)
            if resp.status == 429:
                raise AIError("Batas penggunaan provider tercapai.", 429)
            require(200 <= resp.status < 300, "Provider AI mengembalikan kesalahan.", 502)
            if empty:
                require(resp.status == 200, status=502)
                return {}
            ctype = resp.getheader("Content-Type", "").lower().split(";")[0].strip()
            require(ctype == ("text/event-stream" if stream else "application/json"), status=502)
            if stream:
                return response_stream(resp)
            raw = resp.read(LIMIT+1)
            require(len(raw) <= LIMIT, "Respons AI terlalu besar.", 502)
            payload = json.loads(raw)
            require(isinstance(payload, dict), status=502)
            return payload
    except AIError:
        raise
    except (HTTPException, OSError, ValueError, KeyError, TypeError, OverflowError, RecursionError):
        raise AIError() from None
    finally:
        if timer:
            timer.cancel()


def mapping(value):
    fields(value, ("list_path","models","id","name","chat_path","model_field","prompt_field","answer"))
    for k in ("list_path", "chat_path"):
        safe_path(value[k])
    for k in ("models","id","name","answer"):
        require(isinstance(value[k], str) and POINTER.fullmatch(value[k]))
    for k in ("model_field","prompt_field"):
        require(isinstance(value[k], str) and FIELD.fullmatch(value[k]))
    require(value["model_field"] != value["prompt_field"])
    return value


def pointer(data, path):
    for part in path[1:].split("/"):
        data = data[part]
    return data


def headers(a):
    key = a.get("credential")
    if a["connector"] == "chatgpt":
        return {"Authorization": "Bearer "+secret(a["tokens"]["access_token"])}
    if not key:
        return {}
    if a["connector"] == "anthropic":
        return {"x-api-key": key, "anthropic-version": "2023-06-01"}
    if a["connector"] == "gemini":
        return {"x-goog-api-key": key}
    return {"Authorization": "Bearer "+key}


def upstream(a, path, port, method="GET", body=None, stream=False):
    return request(a["base"], path, port, method, body, headers(a), a["connector"] in NATIVE, stream)


def discover(a, port):
    k = a["connector"]
    next_page = ""
    models = []
    for _ in range(10):
        path = a["mapping"]["list_path"] if k == "custom" else "/models"+next_page
        d = upstream(a, path, port)
        if k == "chatgpt":
            rows = d["models"]
            pairs = [(x["slug"], x["display_name"]) for x in rows if x.get("visibility") == "list"]
        elif k == "gemini":
            rows = d.get("models", [])
            pairs = [(x["name"], x.get("displayName", x["name"])) for x in rows
                     if "generateContent" in x.get("supportedGenerationMethods", [])]
        elif k == "custom":
            m = a["mapping"]
            pairs = [(pointer(r,m["id"]), pointer(r,m["name"])) for r in pointer(d,m["models"])]
        else:
            pairs = [(r["id"], r.get("display_name", r["id"])) for r in d["data"]]
        for ident, name in pairs:
            string(ident, 500); string(name, 240)
            old = next((m for m in a.get("models", []) if m["id"]==ident), None)
            if not any(m["id"]==ident for m in models):
                models.append({"id":ident,"name":name,"key":old["key"] if old else uuid4().hex,
                               "enabled":old.get("enabled",True) if old else True})
        require(len(models) <= 500, "Katalog AI melebihi batas.", 502)
        if k == "gemini" and d.get("nextPageToken"):
            next_page = "?"+urlencode({"pageToken":string(d["nextPageToken"],500)})
        elif k == "anthropic" and d.get("has_more"):
            next_page = "?"+urlencode({"after_id":string(d["last_id"],500)})
        else:
            return models
    raise AIError("Katalog AI tidak selesai dimuat.")


def configured(data, port, previous=None):
    fields(data, ("name", "connector"), ("endpoint", "credential", "mapping"))
    k = data["connector"]
    require(isinstance(k,str) and k in KINDS and k != "chatgpt")
    require(previous is None or k == previous["connector"], "Gunakan profil baru untuk connector berbeda.")
    base = NATIVE.get(k) or data.get("endpoint")
    if k in NATIVE:
        require("endpoint" not in data, "Endpoint native tidak dapat diganti.")
    base_target(base, port, k in NATIVE)
    if previous and base != previous["base"]:
        require("credential" in data, "Konfirmasi ulang kredensial untuk endpoint baru.")
    cred = data.get("credential", previous.get("credential") if previous else None)
    if cred == "":
        cred = None
    if cred is not None:
        secret(cred)
    require(k not in NATIVE or cred, "Provider ini memerlukan API key.")
    if k == "custom":
        spec = mapping(data.get("mapping", previous.get("mapping") if previous else None))
    else:
        require("mapping" not in data)
        spec = None
    a = {"id":previous["id"] if previous else uuid4().hex, "name":string(data["name"],80),
         "connector":k, "base":base,"credential":cred,"auth":"key" if cred else "none",
         "connected":True, "revision":(previous["revision"]+1) if previous else 1,
         "mapping":spec, "models":[]}
    # New credentials or destinations invalidate old opaque model selections.
    if previous and base==previous["base"] and cred==previous.get("credential") and spec==previous.get("mapping"):
        a["models"]=previous["models"]
    a["models"]=discover(a,port)
    return a


def usage(raw, style):
    if not isinstance(raw,dict):
        return None
    pairs = {"openai":("prompt_tokens","completion_tokens"),"anthropic":("input_tokens","output_tokens"),
             "gemini":("promptTokenCount","candidatesTokenCount"),"chatgpt":("input_tokens","output_tokens")}
    x,y=pairs.get(style,pairs["openai"])
    a,b=raw.get(x),raw.get(y)
    if type(a) is int and type(b) is int and 0<=a and 0<=b:
        return {"prompt_tokens":a,"completion_tokens":b}
    return None


def query_model(a, model, query, port):
    with monitoring.observe("ai", a["id"]) as event:
        result = _query_model(a, model, query, port)
        event["metrics"] = result["metrics"]["model_usage"] or {}
        return result


def _query_model(a, model, query, port):
    k=a["connector"]; ident=model["id"]
    if k == "chatgpt":
        d=upstream(a,"/responses",port,"POST",{"model":ident,"input":[{"role":"user","content":query}],
                                                "store":False,"stream":True},True)
        answer=d["answer"]; u=usage(d.get("usage"),k)
    elif k == "anthropic":
        d=upstream(a,"/messages",port,"POST",{"model":ident,"messages":[{"role":"user","content":query}],"max_tokens":2048})
        answer="\n".join(x["text"] for x in d["content"] if x.get("type")=="text");u=usage(d.get("usage"),k)
    elif k == "gemini":
        require(re.fullmatch(r"models/[A-Za-z0-9_.-]+",ident), "Model Gemini tidak didukung.", 422)
        d=upstream(a,"/"+ident+":generateContent",port,"POST",{"contents":[{"role":"user","parts":[{"text":query}]}]})
        answer="\n".join(x["text"] for x in d["candidates"][0]["content"]["parts"] if "text" in x and not x.get("thought"))
        u=usage(d.get("usageMetadata"),k)
    elif k == "custom":
        m=a["mapping"];d=upstream(a,m["chat_path"],port,"POST",{m["model_field"]:ident,m["prompt_field"]:query})
        answer=pointer(d,m["answer"]);u=None
    else:
        d=upstream(a,"/chat/completions",port,"POST",{"model":ident,"messages":[{"role":"user","content":query}],"stream":False})
        answer=d["choices"][0]["message"]["content"];u=usage(d.get("usage"),"openai")
    require(isinstance(answer,str) and bool(answer.strip()) and len(answer)<=100000,"Model tidak memberikan jawaban teks yang didukung.",502)
    return {"mode":"ai","answer":answer,"sources":[],"account":a["name"],"model":model["name"],
            "metrics":{"generation_attempted":True,"model_usage":u}}


def operation(route, payload, port, *, context_prompt=None):
    with LOCK:
        data=read_store()
        if route == "login":
            return oauth.start(data,payload,port)
        if route == "save":
            require(len(data["accounts"]) < 50,"Batas profil AI tercapai.")
            a=configured(payload,port); data["accounts"].append(a)
            write_store(data);return {"account":public(a)}
        fields(payload, ("id",), ("revision","name","endpoint","credential","mapping","model","query","enabled"))
        a=account(data,payload["id"])
        if route == "update":
            fields(payload,("id","revision","name"),("endpoint","credential","mapping"))
            require(type(payload["revision"]) is int and payload["revision"]==a["revision"], "Profil berubah. Muat ulang.",409)
            if a["connector"] in NATIVE:
                require("endpoint" not in payload,"Endpoint native tidak dapat diganti.")
            name=string(payload.get("name",a["name"]),80)
            if a["connector"]=="chatgpt":
                require(not set(payload)&{"endpoint","credential","mapping"},"Gunakan login ulang untuk akun ChatGPT.")
                a["name"]=name; a["revision"]+=1
            else:
                config={"name":name,"connector":a["connector"]}
                if a["connector"] not in NATIVE:
                    config["endpoint"]=payload.get("endpoint",a["base"])
                for k in ("credential","mapping"):
                    if k in payload:config[k]=payload[k]
                new=configured(config,port,a)
                data["accounts"][data["accounts"].index(a)]=new; a=new
            write_store(data);return {"account":public(a)}
        if route in ("delete","disconnect"):
            fields(payload,("id","revision"))
            require(type(payload["revision"]) is int and payload["revision"]==a["revision"],"Profil berubah. Muat ulang.",409)
            require(route!="disconnect" or a["connector"]=="chatgpt","Hapus profil API untuk memutus koneksi.")
            confirmed=None
            if a["connector"]=="chatgpt":
                confirmed=oauth.disconnect(a,port)
                a["revision"]+=1
                oauth.cancel_account(a["id"])
            if route=="delete": data["accounts"].remove(a)
            write_store(data);return {"deleted":route=="delete","revocation_confirmed":confirmed}
        require(a["connected"], "Akun terputus; sambungkan kembali.",401)
        if route == "refresh":
            fields(payload,("id","revision"))
            require(type(payload["revision"]) is int and payload["revision"]==a["revision"],"Profil berubah. Muat ulang.",409)
            oauth.ensure_token(data,a,port)
            a["models"]=discover(a,port);a["revision"]+=1
            write_store(data);return {"account":public(a)}
        if route == "model":
            fields(payload,("id","revision","model","enabled"))
            require(type(payload["revision"]) is int and payload["revision"]==a["revision"],"Profil berubah. Muat ulang.",409)
            require(type(payload["enabled"]) is bool)
            model=next((m for m in a["models"] if m["key"]==payload["model"]),None)
            require(model is not None,"Pilih model dari katalog akun ini.",422)
            model["enabled"]=payload["enabled"];a["revision"]+=1
            write_store(data);return {"account":public(a)}
        if route == "chat":
            fields(payload,("id","revision","model","query"))
            require(type(payload["revision"]) is int and payload["revision"]==a["revision"],"Profil berubah. Pilih ulang model.",409)
            model=next((m for m in a["models"] if m["key"]==payload["model"]),None)
            require(model is not None and model.get("enabled",True),"Pilih model aktif dari katalog akun ini.",422)
            q=string(payload["query"],500)
            oauth.ensure_token(data,a,port)
            if context_prompt is not None:
                require(isinstance(context_prompt,str) and 0<len(context_prompt)<=16000,"Konteks model tidak valid.")
            return query_model(a,model,context_prompt if context_prompt is not None else q,port)
        raise AIError("Operasi AI tidak ditemukan.",404)

# Delayed import separates login/session code from registry and inference.
from . import oauth
