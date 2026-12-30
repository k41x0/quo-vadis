"""Quo Vadis Atlas v1. Parse only data, never extract archive paths or run package code."""
import base64
from collections import defaultdict
from hashlib import sha256
from io import BytesIO, IOBase
import json
from pathlib import Path
import re
import stat
import struct
import unicodedata
from zipfile import BadZipFile, ZipFile, ZipInfo, ZIP_DEFLATED, ZIP_STORED
import zlib

ROOT = Path(__file__).resolve().parent
EXAMPLE = ROOT / "examples" / "atlas-toko"
VERSION = "1.0.0"
FILES = ("manifest.json", "knowledge/concepts.json", "knowledge/concept-mappings.json")
MAX_FILES = 20
RESOURCE = r"resources/[a-z0-9]+(?:-[a-z0-9]+)*\.md"


class InvalidPackage(ValueError):
    pass


def require(ok, detail):
    if not ok:
        raise InvalidPackage(detail)


def normalize(label):
    return " ".join(unicodedata.normalize("NFKC", label).casefold().split())


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def unique_object(pairs):
    result = {}
    for k, v in pairs:
        require(k not in result, f"Kunci JSON berulang: {k}.")
        result[k] = v
    return result


def decode(raw, path):
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise InvalidPackage(f"{path} harus berupa JSON UTF-8 yang valid.") from exc


def keys(obj, expected, where):
    require(isinstance(obj, dict) and set(obj) == set(expected.split()),
            f"{where} wajib berisi tepat kolom {expected.replace(' ', ', ')}.")


def string(value, limit, field, optional=False):
    require(isinstance(value, str) and len(value) <= limit and (optional or value.strip())
            and value == value.strip() and not re.search(r"[\x00-\x1f\ud800-\udfff]", value),
            f"Periksa {field}, maksimum {limit} karakter satu baris.")
    return value


def identifier(value, field):
    require(re.fullmatch(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*", string(value, 64, field)),
            f"{field} hanya boleh memakai huruf ASCII, angka dan tanda hubung.")


def records(rows, limit, field):
    require(isinstance(rows, list) and 1 <= len(rows) <= limit,
            f"{field} harus berisi 1–{limit} entri.")


def validate(meta, builtin=False):
    manifest, registry, relations = meta
    keys(manifest, "schema_version id name description provenance resources", FILES[0])
    keys(registry, "schema_version concepts", FILES[1])
    keys(relations, "schema_version mappings", FILES[2])
    for path, obj in zip(FILES, meta):
        require(obj["schema_version"] == VERSION, f"{path} memerlukan schema_version {VERSION}.")
    slug = string(manifest["id"], 64, "id")
    require(re.fullmatch(r"atlas-[a-z0-9]+(?:-[a-z0-9]+)*", slug), "Gunakan id seperti atlas-toko.")
    require((slug == "atlas-compass") == builtin, "ID atlas-compass khusus koleksi bawaan.")
    string(manifest["name"], 48, "name")
    string(manifest["description"], 280, "description", optional=True)
    keys(manifest["provenance"], "source revision", "provenance")
    for field in ("source", "revision"):
        string(manifest["provenance"][field], 160, "provenance."+field)
    records(manifest["resources"], MAX_FILES, "resources")
    resources, paths = {}, set()
    for resource in manifest["resources"]:
        keys(resource, "resource_id title path", "resource")
        rid = resource["resource_id"]
        identifier(rid, "resource_id")
        path = string(resource["path"], 180, "path")
        valid_path = (re.fullmatch(r"docs/[a-z0-9-]+\.md", path) or path == "atlas/atlas-compass/README.md"
                      ) if builtin else re.fullmatch(RESOURCE, path)
        require(valid_path, f"Jalur sumber tidak valid: {path}.")
        string(resource["title"], 180, "title")
        require(rid not in resources and path not in paths, f"resource_id atau path berulang: {rid}.")
        resources[rid] = path
        paths.add(path)
    records(registry["concepts"], 1000, "concepts")
    owners = {}
    for concept in registry["concepts"]:
        keys(concept, "concept_id label aliases scope canonical_owner", "concept")
        cid = concept["concept_id"]
        identifier(cid, "concept_id")
        require(cid not in owners, f"concept_id berulang: {cid}.")
        string(concept["label"], 120, "label")
        string(concept["scope"], 280, "scope")
        aliases = concept["aliases"]
        require(isinstance(aliases, list) and len(aliases) <= 24, f"Periksa aliases untuk {cid}.")
        for alias in aliases:
            string(alias, 120, "alias")
        owner = concept["canonical_owner"]
        identifier(owner, "canonical_owner")
        require(owner in resources, f"canonical_owner tidak terdaftar untuk {cid}.")
        owners[cid] = owner
    records(relations["mappings"], 5000, "mappings")
    seen, resolved, covered = set(), set(), set()
    for mapping in relations["mappings"]:
        keys(mapping, "concept_id target_id role", "mapping")
        cid, target, role = mapping["concept_id"], mapping["target_id"], mapping["role"]
        identifier(cid, "concept_id")
        identifier(target, "target_id")
        require(cid in owners and target in resources, f"Relasi {cid} ke {target} tidak ditemukan.")
        require(role in ("canonical-owner", "supporting", "cross-reference"), "Role pemetaan tidak valid.")
        require((cid, target) not in seen, f"Pemetaan {cid} ke {target} berulang.")
        seen.add((cid, target))
        covered.add(target)
        if role == "canonical-owner":
            require(target == owners[cid], f"Pemilik utama {cid} tidak cocok.")
            resolved.add(cid)
    require(resolved == set(owners), "Setiap konsep harus punya satu pemetaan canonical-owner.")
    require(covered == set(resources), "Setiap sumber harus muncul di mappings.")
    return paths


def snapshot(meta, documents):
    """Fingerprint canonical JSON plus the exact bytes of each declared source."""
    artifacts = {name: sha256(canonical(obj)).hexdigest() for name, obj in zip(FILES, meta)}
    artifacts.update({name: sha256(text.encode()).hexdigest() for name, text in documents.items()})
    return sha256(canonical(artifacts)).hexdigest()


def summary(meta, digest):
    manifest, registry, relations = meta
    return {"package_id": manifest["id"], "schema_version": VERSION, "snapshot_sha256": digest,
            "provenance": manifest["provenance"], "counts": {"resources": len(manifest["resources"]),
            "concepts": len(registry["concepts"]), "mappings": len(relations["mappings"])}}


def read_zip(source):
    # The UI sends the file directly. Older JSON clients can still send Base64.
    require(isinstance(source, (str, IOBase)), "Pilih satu ZIP.")
    try:
        if isinstance(source, str):
            source = BytesIO(base64.b64decode(source, validate=True))
        with ZipFile(source) as archive:
            require(len(archive.infolist()) <= MAX_FILES+5, "Paket berisi terlalu banyak entri.")
            files, seen = {}, set()
            for entry in archive.infolist():
                name = entry.filename
                require(name == entry.orig_filename and not stat.S_ISLNK(entry.external_attr >> 16)
                        and not entry.flag_bits & 1 and entry.compress_type in (ZIP_STORED, ZIP_DEFLATED),
                        "Paket berisi tautan, enkripsi atau kompresi yang tidak didukung.")
                require(name not in seen, f"Entri ZIP berulang: {name[:120]}.")
                seen.add(name)
                if name in ("knowledge/", "resources/") and entry.file_size == 0:
                    continue
                require(name in FILES or re.fullmatch(RESOURCE, name), f"Berkas di luar kontrak: {name[:120]}.")
                files[name] = entry
            for path in FILES:
                require(path in files, f"Berkas wajib tidak ditemukan: {path}.")
            meta = [decode(archive.read(files[p]), p) for p in FILES]
            paths = validate(meta)
            require(paths == set(files).difference(FILES), "Isi resources/ harus persis sama dengan manifest.")
            docs = {}
            for resource in meta[0]["resources"]:
                path = resource["path"]
                docs[path] = archive.read(files[path]).decode("utf-8")
            return meta, docs
    except InvalidPackage:
        raise
    except (BadZipFile, UnicodeError, ValueError, EOFError, struct.error, zlib.error, NotImplementedError, OSError) as exc:
        raise InvalidPackage("ZIP rusak atau isinya bukan UTF-8.") from exc


def example_zip():
    data = BytesIO()
    with ZipFile(data, "w") as archive:
        for name in (*FILES, "resources/pengiriman.md"):
            path = EXAMPLE / name
            if path.resolve() != path:
                raise OSError("Unexpected template location")
            archive.writestr(ZipInfo(name), path.read_bytes())
    return data.getvalue()


def quick_package(ident, name, description, documents):
    resources, concepts, mappings = [], [], []
    for n, original in enumerate(documents, 1):
        rid = f"doc-{n}"
        resources.append(dict(resource_id=rid, title=original, path=f"resources/{rid}.md"))
        concepts.append(dict(concept_id=rid, label=Path(original).stem[:120].strip() or rid,
                             aliases=[], scope=original, canonical_owner=rid))
        mappings.append(dict(concept_id=rid, target_id=rid, role="canonical-owner"))
    meta = [dict(schema_version=VERSION, id="atlas-"+ident, name=name, description=description,
                 provenance=dict(source="Impor dokumen", revision="local"), resources=resources),
            dict(schema_version=VERSION, concepts=concepts), dict(schema_version=VERSION, mappings=mappings)]
    validate(meta)
    return meta


def lookup_index(meta):
    manifest, registry, relations = meta
    by_id, by_label = {}, defaultdict(set)
    for concept in registry["concepts"]:
        cid = concept["concept_id"]
        by_id[cid] = concept
        for label in [concept["label"], *concept["aliases"]]:
            by_label[normalize(label)].add(cid)
    # Supporting mappings describe related material, never an alternate canonical owner.
    targets = defaultdict(list)
    for row in relations["mappings"]:
        if row["role"] == "supporting":
            targets[row["concept_id"]].append(row["target_id"])
    return by_id, by_label, targets
