"""Local Atlas catalogue. Collection IDs select data, never executable code."""
from contextlib import closing, contextmanager
from http.client import HTTPConnection, HTTPException
import json
from pathlib import Path
import re
import sqlite3
import monitoring
from uuid import uuid4

from . import package, external
from .package import MAX_FILES
from .retrieval import (MAX_CONTEXT_CHARS, MIN_CONTEXT_CHARS, ask_compass, ask_documents,
                        ask_package, build_index, compass_config, sections)

DATABASE = Path(__file__).resolve().parents[1] / ".quo-vadis" / "atlas.sqlite3"


class AtlasError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


@contextmanager
def database():
    DATABASE.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if DATABASE.parent.is_symlink() or DATABASE.is_symlink():
        raise OSError("Unexpected Atlas storage path")
    with closing(sqlite3.connect(DATABASE)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("""CREATE TABLE IF NOT EXISTS collections (
            id TEXT PRIMARY KEY, name TEXT NOT NULL, name_key TEXT UNIQUE NOT NULL,
            description TEXT NOT NULL, kind TEXT NOT NULL, files TEXT NOT NULL,
            endpoint TEXT NOT NULL, documents TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS packages (
            collection_id TEXT PRIMARY KEY, package_id TEXT UNIQUE NOT NULL,
            metadata TEXT NOT NULL, snapshot TEXT NOT NULL
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS connectors (
            collection_id TEXT PRIMARY KEY, config TEXT NOT NULL
        )""")
        yield db


def collection_category(kind):
    if kind in ("builtin", "package", "documents"):
        return "atlas-managed"
    if kind == "service":
        return "external"
    raise AtlasError("Pilih jenis sumber RAG.")


def catalogue_profile(item):
    category = collection_category(item["kind"])
    return dict(item, category=category,
                capabilities=item.get("connector", {}).get("capabilities",
                    {"ask": True, "retrieve": category == "atlas-managed"}))


def catalogue():
    builtin = compass_config()
    items = [dict(builtin, kind="builtin")] if builtin else []
    if DATABASE.exists():
        with database() as db:
            for row in db.execute("""SELECT id,name,description,kind,files,endpoint,revision,metadata,snapshot,config
                                     FROM collections LEFT JOIN packages ON id=packages.collection_id
                                     LEFT JOIN connectors ON id=connectors.collection_id ORDER BY name_key"""):
                item = dict(row, files=json.loads(row["files"]))
                metadata, digest = item.pop("metadata"), item.pop("snapshot")
                config = item.pop("config")
                if config:
                    item["connector"] = external.summary(json.loads(config))
                if metadata:
                    item["package"] = package.summary(json.loads(metadata), digest)
                items.append(item)
    return [catalogue_profile(item) for item in items]


def prepare_package(encoded):
    meta, documents = package.read_zip(encoded)
    for path, body in documents.items():
        if "\x00" in body or not next(sections(path, body), None):
            raise AtlasError(f"{path} harus berisi paragraf Markdown yang bisa dicari.")
    return meta, documents, package.snapshot(meta, documents)


def inspect_package(encoded):
    meta, docs, digest = prepare_package(encoded)
    return dict(package.summary(meta, digest), name=meta[0]["name"],
                description=meta[0]["description"], files=list(docs),
                category=collection_category("package"))


def text(value, limit, label, required=True):
    if not isinstance(value, str) or len(value.strip()) > limit or (required and not value.strip()):
        raise AtlasError(f"Periksa {label}. Batasnya {limit} karakter.")
    try:
        value.encode("utf-8")
    except UnicodeError as error:
        raise AtlasError(f"Periksa format teks {label}.") from error
    return value.strip()


def validate_upload(files):
    if not isinstance(files, list) or not 1 <= len(files) <= MAX_FILES:
        raise AtlasError(f"Pilih 1–{MAX_FILES} berkas Markdown atau teks.")
    documents = {}
    for file in files:
        if not isinstance(file, dict):
            raise AtlasError("Format berkas tidak valid.")
        name = text(file.get("name"), 180, "nama berkas")
        if not re.fullmatch(r"[^/\\\x00-\x1f]+\.(?:md|txt)", name, re.I):
            raise AtlasError("Gunakan berkas .md atau .txt tanpa jalur direktori.")
        if name.casefold() in (key.casefold() for key in documents):
            raise AtlasError("Nama berkas harus unik.")
        body = file.get("text")
        if not isinstance(body, str) or not body.strip() or "\x00" in body:
            raise AtlasError(f"{name} harus berisi teks UTF-8.")
        try:
            body.encode("utf-8")
        except UnicodeError as error:
            raise AtlasError(f"{name} bukan teks UTF-8 yang valid.") from error
        if not next(sections(name, body), None):
            raise AtlasError(f"{name} belum memiliki paragraf yang bisa dicari.")
        documents[name] = body
    return documents


def service_address(endpoint, server_port):
    # No DNS, credentials, URL parameters or redirects. Only an explicit local HTTP target.
    match = re.fullmatch(r"http://(?:127\.0\.0\.1|localhost):([0-9]{1,5})(/[\w./-]*)", endpoint, re.ASCII)
    if not match or not 1024 <= int(match[1]) <= 65535 or int(match[1]) == server_port:
        raise AtlasError("Gunakan layanan lokal di port berbeda, misalnya http://127.0.0.1:9000/ask.")
    return int(match[1]), match[2]


def lookup(db, ident, revision=None):
    if not isinstance(ident, str) or not re.fullmatch("[0-9a-f]{32}", ident):
        raise AtlasError("Koleksi tidak ditemukan.", 404)
    row = db.execute("SELECT * FROM collections WHERE id=?", (ident,)).fetchone()
    if row is None:
        raise AtlasError("Koleksi tidak ditemukan. Muat ulang daftar RAG.", 404)
    if revision is not None and revision != row["revision"]:
        raise AtlasError("Koleksi berubah. Pilih ulang sumber di menu Koleksi.", 409)
    return row


def save(data, server_port):
    kind = data.get("kind")
    builtin = compass_config()
    if kind == "builtin" or (builtin and data.get("id") == builtin["id"]):
        raise AtlasError("Koleksi bawaan dilindungi.", 403)
    if "id" in data or "revision" in data:
        raise AtlasError("RAG yang terdaftar tidak dapat diedit. Tambahkan koleksi baru atau hapus koleksi lama secara eksplisit.", 403)
    category = collection_category(kind)
    if "category" in data and data["category"] != category:
        raise AtlasError("Kategori RAG tidak sesuai dengan jenis sumber.")
    if "connector" in data and kind != "service":
        raise AtlasError("Connector hanya untuk External RAG.")
    endpoint, documents, meta, config = "", {}, None, None
    if kind == "package":
        meta, documents, digest = prepare_package(data.get("archive"))
        name, description = meta[0]["name"], meta[0]["description"]
    else:
        name = text(data.get("name"), 48, "nama RAG")
        description = text(data.get("description", ""), 280, "deskripsi", required=False)
    if builtin and name.casefold() == builtin["name"].casefold():
        raise AtlasError("Nama koleksi sudah dipakai.", 409)
    if kind == "service":
        endpoint = text(data.get("endpoint"), 240, "alamat layanan")
        if "connector" in data:
            config = external.prepare(data["connector"], endpoint, server_port)
        else:
            service_address(endpoint, server_port)
    elif kind == "documents":
        documents = validate_upload(data.get("files"))
    elif kind != "package":
        raise AtlasError("Pilih jenis sumber RAG.")
    try:
        with database() as db:
            db.execute("BEGIN IMMEDIATE")
            ident = uuid4().hex
            filenames = list(documents)
            if kind == "documents":
                meta = package.quick_package(ident, name, description, documents)
                documents = {r["path"]: documents[r["title"]] for r in meta[0]["resources"]}
                digest = package.snapshot(meta, documents)
            if documents:
                build_index(tuple(documents.items()))
            values = (name, name.casefold(), description, kind, json.dumps(filenames),
                      endpoint, json.dumps(documents, ensure_ascii=False), ident)
            db.execute("""INSERT INTO collections
                       (name,name_key,description,kind,files,endpoint,documents,id)
                       VALUES (?,?,?,?,?,?,?,?)""", values)
            if config:
                db.execute("INSERT INTO connectors (collection_id,config) VALUES (?,?)",
                           (ident, json.dumps(config)))
            if meta:
                db.execute("""INSERT INTO packages (collection_id,package_id,metadata,snapshot)
                           VALUES (?,?,?,?)""",
                           (ident, meta[0]["id"], json.dumps(meta), digest))
    except sqlite3.IntegrityError as error:
        raise AtlasError("Nama atau ID paket sudah dipakai. Gunakan identitas baru atau hapus koleksi lama secara eksplisit.", 409) from error
    return ident


def remove(ident, revision=None):
    builtin = compass_config()
    if builtin and ident == builtin["id"]:
        raise AtlasError("Koleksi bawaan dilindungi.", 403)
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        lookup(db, ident, revision)
        db.execute("DELETE FROM connectors WHERE collection_id=?", (ident,))
        db.execute("DELETE FROM packages WHERE collection_id=?", (ident,))
        db.execute("DELETE FROM collections WHERE id=?", (ident,))
    build_index.cache_clear()


def ask_service(endpoint, query, server_port):
    port, path = service_address(endpoint, server_port)
    try:
        with closing(HTTPConnection("127.0.0.1", port, timeout=10)) as conn:
            conn.request("POST", path, json.dumps({"query": query}), {"Content-Type": "application/json"})
            response = conn.getresponse()
            raw = response.read(65537)
            if response.status != 200 or len(raw) > 65536:
                raise ValueError
            result = json.loads(raw)
        answer, sources = result["answer"], result["sources"]
        if not isinstance(answer, str) or not isinstance(sources, list) or len(answer) > 12000:
            raise ValueError
        if not all(isinstance(s, str) and 1 <= len(s.strip()) <= 500 for s in sources):
            raise ValueError
    except (OSError, HTTPException, ValueError, TypeError, KeyError, RecursionError) as error:
        raise AtlasError("Layanan RAG tidak tersedia atau format jawabannya tidak sesuai.", 502) from error
    if not sources or not answer.strip():
        return {"mode": "insufficient", "answer": "Layanan belum memberikan cukup bukti.", "sources": []}
    return {"mode": "service", "answer": answer.strip(), "sources": [{"title": s} for s in sources]}


def ask(ident, query, server_port, revision=None, previous_query=None,
        budget=MAX_CONTEXT_CHARS, retrieval_only=False, external_mode=None):
    # Collection identifiers are generated by Atlas (or the fixed built-in ID).
    # Do not persist arbitrary request values as telemetry target names.
    target = ident if isinstance(ident, str) and (ident == "atlas-compass" or re.fullmatch(r"[0-9a-f]{32}", ident)) else None
    with monitoring.observe("rag", target) as event:
        result = _ask(ident, query, server_port, revision, previous_query, budget, retrieval_only, external_mode)
        metrics = result.get("metrics", {})
        event["status"] = "degraded" if result.get("mode") == "fallback" else "ok"
        event["metrics"] = {**(metrics.get("model_usage") or {}), "evidence_chars": metrics.get("evidence_chars"),
                            "generation_attempted": int(bool(metrics.get("generation_attempted")))}
        return result


def _ask(ident, query, server_port, revision=None, previous_query=None,
        budget=MAX_CONTEXT_CHARS, retrieval_only=False, external_mode=None):
    if type(budget) is not int or not MIN_CONTEXT_CHARS <= budget <= MAX_CONTEXT_CHARS:
        raise AtlasError(f"Batas konteks harus {MIN_CONTEXT_CHARS}–{MAX_CONTEXT_CHARS} karakter.")
    options = dict(previous_query=previous_query, budget=budget, retrieval_only=retrieval_only)
    builtin = compass_config()
    if builtin and ident == builtin["id"]:
        if external_mode is not None:
            raise AtlasError("Mode External RAG hanya untuk connector.")
        return ask_compass(query, **options)
    with database() as db:
        db.execute("BEGIN")
        item = lookup(db, ident, revision)
        record = db.execute("SELECT * FROM packages WHERE collection_id=?", (ident,)).fetchone()
        connection = db.execute("SELECT config FROM connectors WHERE collection_id=?", (ident,)).fetchone()
    if item["kind"] == "service":
        if connection:
            return external.ask(json.loads(connection["config"]), item["endpoint"], server_port,
                                query, budget, retrieval_only, external_mode)
        if external_mode not in (None, "ask"):
            raise AtlasError("Layanan lama hanya menyediakan jawaban.", 422)
        if retrieval_only:
            raise AtlasError("Layanan ini hanya menyediakan jawaban, bukan bukti retrieval terstruktur.", 422)
        return ask_service(item["endpoint"], query, server_port)
    if external_mode is not None:
        raise AtlasError("Mode External RAG hanya untuk connector.")
    documents = json.loads(item["documents"])
    if record:
        meta = json.loads(record["metadata"])
        if package.snapshot(meta, documents) != record["snapshot"]:
            raise AtlasError("Isi koleksi berubah di luar Atlas. Impor ulang paket.", 503)
        return ask_package(query, meta, documents, record["snapshot"], quick=item["kind"] == "documents", **options)
    if item["kind"] != "documents":
        raise AtlasError("Metadata paket hilang. Impor ulang paket.", 503)
    # Existing local documents from before the package format stay readable.
    return ask_documents(query, build_index(tuple(documents.items())), **options)
