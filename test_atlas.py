"""Exercise the local collection API without touching a real workspace."""
from base64 import b64encode
from io import BytesIO
import json
import re
from zipfile import ZipFile, ZIP_DEFLATED
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import atlas
from test_serve import Request


def archive(files):
    buf = BytesIO()
    with ZipFile(buf, "w", ZIP_DEFLATED) as output:
        for path, value in files.items():
            output.writestr(path, json.dumps(value) if isinstance(value, dict) else value)
    return b64encode(buf.getvalue()).decode()


def template():
    response = Request("GET", "/api/rags/template.zip", "127.0.0.1:4141").wfile.getvalue()
    headers, data = response.split(b"\r\n\r\n", 1)
    assert b"Content-Type: application/zip" in headers
    with ZipFile(BytesIO(data)) as z:
        return {name: json.loads(z.read(name)) if name.endswith(".json") else z.read(name).decode()
                for name in z.namelist()}


@patch.dict("os.environ", QV_COMPASS_MODEL="")
class AtlasCatalogue(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        database = patch.object(atlas, "DATABASE", Path(tmp.name)/"atlas.sqlite3")
        database.start()
        self.addCleanup(database.stop)
        self.builtin = self.api()["items"][0]
        self.docs = {"name": "Pabrik", "kind": "documents", "description": "Data uji",
                     "files": [{"name": "mesin.md", "text": "# Mesin\nProduksi Zolara 715 unit."},
                               {"name": "stok.txt", "text": "Rak Tembira memuat 539 unit."}]}
        self.service = {"name": "Layanan", "kind": "service", "endpoint": "http://localhost:9000/ask"}

    def api(self, route="", data=None, status=200):
        response = Request("GET" if data is None else "POST", "/api/rags"+route, "127.0.0.1:4141",
                           body=json.dumps(data).encode()).wfile.getvalue()
        self.assertTrue(response.startswith(f"HTTP/1.0 {status} ".encode()), response[:280])
        return json.loads(response.split(b"\r\n\r\n", 1)[1])

    @patch("atlas.HTTPConnection")
    def test_rag_categories_are_derived_and_preserve_collection_boundaries(self, connection):
        self.assertEqual(self.builtin["category"], "atlas-managed")
        self.assertEqual(self.builtin["capabilities"], {"ask": True, "retrieve": True})
        package_data = {"kind": "package", "archive": b64encode(atlas.package.example_zip()).decode()}
        self.assertEqual(self.api("/inspect", package_data)["category"], "atlas-managed")
        for invalid in (dict(self.docs, category="external"),
                        dict(self.service, category="atlas-managed"),
                        dict(package_data, category="external"),
                        dict(self.docs, category=None),
                        dict(self.service, category="remote"),
                        dict(self.service, kind=[])):
            self.api("/save", invalid, 400)
        self.assertFalse(atlas.DATABASE.exists())
        docs = self.api("/save", self.docs)["id"]  # Legacy client: no category.
        package_id = self.api("/save", dict(package_data, category="atlas-managed"))["id"]
        external = self.api("/save", dict(self.service, category="external"))["id"]
        profiles = {item["id"]: item for item in self.api()["items"]}
        for ident in (docs, package_id):
            self.assertEqual(profiles[ident]["category"], "atlas-managed")
            self.assertEqual(profiles[ident]["capabilities"], {"ask": True, "retrieve": True})
        self.assertEqual(profiles[external]["category"], "external")
        self.assertEqual(profiles[external]["capabilities"], {"ask": True, "retrieve": False})
        self.assertEqual(profiles[external]["files"], [])
        self.assertNotIn("package", profiles[external])
        self.api("/retrieve", {"id": external, "query": "stok"}, 422)
        self.api("/save", dict(self.service, id=external, category="atlas-managed"), 403)
        self.api("/delete", {"id": external})
        connection.assert_not_called()
        self.assertEqual({item["id"] for item in self.api()["items"]}, {self.builtin["id"], docs, package_id})

    def test_import_reopen_and_isolation(self):
        self.assertEqual(self.api()["items"], [self.builtin])
        saved = self.api("/save", self.docs)
        self.assertNotIn("Produksi Zolara", json.dumps(saved))
        self.assertEqual(saved["items"][1]["package"]["counts"]["concepts"], 2)
        self.assertEqual(self.api()["items"], saved["items"])
        self.assertTrue(atlas.DATABASE.is_file())
        for query, expected, path in [("Produksi Zolara", "715", "mesin.md"),
                                      ("Rak Tembira", "539", "stok.txt")]:
            result = self.api("/ask", {"id":saved["id"], "query":query})
            self.assertIn(expected, result["answer"])
            self.assertEqual(result["sources"][0]["path"], path)
            compass = self.api("/ask", {"id":self.builtin["id"], "query":query})
            self.assertEqual(compass["mode"], "insufficient")
        other = self.api("/save", dict(self.docs, name="Gudang", files=[
            {"name":"mesin.md", "text":"# Mesin\nProduksi Zolara 941 unit."}]))
        result = self.api("/ask", {"id":other["id"], "query":"Produksi Zolara"})
        self.assertNotIn("715", result["answer"])
        self.assertIn("941", result["answer"])

    def test_retrieve_without_generation_budget_and_isolation(self):
        saved = self.api("/save", self.docs)
        other = self.api("/save", dict(self.docs, name="Gudang",
                                       files=[{"name":"mesin.md","text":"# Mesin\nProduksi Zolara 941 unit."}]))
        question = {"id": saved["id"], "query": "Produksi Zolara"}
        with patch.dict("os.environ", QV_COMPASS_MODEL="test"), patch("atlas.retrieval.generate") as model:
            result = self.api("/retrieve", dict(question, context_budget_chars=500))
            model.assert_not_called()
        self.assertEqual(result["mode"], "retrieval")
        self.assertNotIn("answer", result)
        self.assertIn("715", result["sources"][0]["evidence"])
        self.assertNotIn("941", json.dumps(result))
        self.assertEqual(result["metrics"]["model_usage"]["total_tokens"], 0)
        self.assertFalse(result["metrics"]["generation_attempted"])
        self.assertLessEqual(result["metrics"]["evidence_chars"], 500)
        self.assertEqual(result["snapshot_sha256"], saved["items"][1]["package"]["snapshot_sha256"])
        for invalid in [499, 6001, True, "1000", None]:
            self.api("/retrieve", dict(question, context_budget_chars=invalid), 400)
        self.assertIn("941", self.api("/retrieve", dict(question, id=other["id"]))["sources"][0]["evidence"])
        self.assertEqual(self.api("/retrieve", dict(question, id=self.builtin["id"]))["mode"], "insufficient")
        self.api("/retrieve", dict(question, previous_query=[]), 400)

    def test_context_budget_can_abstain_without_replacing_best_evidence(self):
        text = "# Informasi Zolara\n" + "Zolara tersedia. " * 90
        saved = self.api("/save", dict(self.docs, files=[{"name":"long.md","text":text}]))
        result = self.api("/retrieve", {"id":saved["id"],"query":"Zolara tersedia","context_budget_chars":500})
        self.assertEqual(result["mode"], "insufficient")
        self.assertTrue(result["metrics"]["budget_limited"])
        self.assertEqual(result["sources"], [])
        self.assertEqual(result["metrics"]["evidence_chars"], 0)

    def test_long_plain_text_returns_a_bounded_passage(self):
        plain = "Stok bahan baku tersedia.\n" * 420 + "Daya panel Xalara 420 watt."
        saved = self.api("/save", dict(self.docs, files=[{"name":"daya.txt", "text":plain}]))
        result = self.api("/ask", {"id":saved["id"], "query":"panel Xalara"})
        self.assertIn("420 watt", result["answer"])
        self.assertLessEqual(len(result["sources"][0]["excerpt"]), 2000)
        self.assertEqual(result["sources"][0]["end"], 421)

    def test_no_edit_delete_and_protection(self):
        saved = self.api("/save", self.docs)
        ident = saved["id"]
        question = {"id": ident, "query": "Produksi Zolara"}
        self.api("/save", dict(self.docs, name="PABRIK"), 409)
        for change in [
            {"id": ident, "kind": "documents", "name": "Baru"},
            dict(self.docs, id=ident, description="Baru"),
            dict(self.docs, id=ident, files=[{"name": "baru.md", "text": "Unit Ziun."}]),
            dict(self.docs, id=ident, revision=1),
            dict(self.docs, revision=1, name="Duplikat"),
            dict(self.docs, id=None, name="Duplikat"),
        ]:
            self.api("/save", change, 403)
        self.assertEqual(self.api()["items"], saved["items"])
        self.assertIn("715", self.api("/ask", question)["answer"])
        self.api("/delete", {"id": ident})
        self.api("/ask", question, 404)
        self.api("/delete", {"id": self.builtin["id"]}, 403)
        self.api("/save", dict(self.docs, id=self.builtin["id"]), 403)
        self.assertEqual(self.api()["items"], [self.builtin])
        self.assertNotEqual(self.api("/save", self.docs)["id"], ident)

    def test_invalid_sources(self):
        for file in [{"name":"berkas.py","text":"abc"}, {"name":"../a.md","text":"a"},
                     {"name":"a.md","text":" "}]:
            self.api("/save",dict(self.docs,files=[file]),400)
        for url in ["https://example.org/ask", "http://localhost:4141/ask",
                    "http://localhost:9000/ask?token=x", "http://localhost@host:9000/ask"]:
            self.api("/save",dict(self.service,endpoint=url),400)
        self.assertEqual(self.api()["items"], [self.builtin])
        for route in ("/inspect", "/save", "/delete", "/ask"):
            resp = Request("POST", "/api/rags"+route, "127.0.0.1:4141", origin="http://other")
            self.assertTrue(resp.wfile.getvalue().startswith(b"HTTP/1.0 403"))

    @patch("atlas.HTTPConnection")
    def test_service_queries_only_the_selected_endpoint(self, connection):
        saved = self.api("/save", self.service)
        self.api("/retrieve", {"id": saved["id"], "query":"stok"},422)
        connection.assert_not_called()
        question = {"query":"Ada stok?", "id":saved["id"], "revision":1}
        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = b'{"answer":"Ada [1]","sources":["Gudang"]}'
        result = self.api("/ask",question)
        self.assertEqual(result["mode"],"service")
        connection.assert_called_with("127.0.0.1",9000,timeout=10)
        args = connection.return_value.request.call_args.args
        self.assertEqual(args[:2], ("POST","/ask"))
        self.assertEqual(json.loads(args[2]),{"query":"Ada stok?"})
        response.read.return_value = b'{"answer":"Ada","sources":[]}'
        self.assertEqual(self.api("/ask",question)["mode"],"insufficient")
        response.read.return_value = b'{"answer":"Ada","sources":"invalid"}'
        self.api("/ask",question,502)
        connection.return_value.request.side_effect = TimeoutError()
        self.api("/ask",question,502)
        self.api("/save",dict(self.service,id=saved["id"],endpoint="http://127.0.0.1:9100/ask"),403)
        self.assertEqual(self.api()["items"], saved["items"])
        connection.reset_mock()
        self.api("/ask",dict(question, revision=2),409)
        connection.assert_not_called()

    def test_documented_example_and_preview(self):
        files = template()
        self.assertEqual(len(files), 4)
        guide = (Path(__file__).parent/"docs/format-rag.md").read_text()
        blocks = re.findall(r"```json\n(.*?)\n```", guide, re.S)
        self.assertEqual(len(blocks), len(atlas.package.FILES))
        for path, block in zip(atlas.package.FILES, blocks):
            self.assertEqual(files[path], json.loads(block))
        self.assertIn(files["resources/pengiriman.md"], guide)
        data = {"kind": "package", "archive": b64encode(atlas.package.example_zip()).decode()}
        preview = self.api("/inspect", data)
        self.assertFalse(atlas.DATABASE.exists())
        self.assertEqual(preview["counts"], {"resources": 1, "concepts": 1, "mappings": 1})
        self.assertEqual(preview["package_id"], "atlas-toko")
        self.assertNotIn("Selasa", json.dumps(preview))
        self.assertEqual(self.api("/inspect", {"archive": archive(files)}), preview)
        saved = self.api("/save", data)
        self.assertEqual(self.api()["items"][1]["package"]["snapshot_sha256"], preview["snapshot_sha256"])
        for query in ["hari kirim", "GC-001", "JADWAL PENGIRIMAN", "Apa itu waktu  ekspedisi?"]:
            result = self.api("/ask", {"id": saved["id"], "query": query})
            self.assertIn("Selasa", result["answer"])
            self.assertEqual(result["concept_id"], "GC-001")
            self.assertEqual(result["sources"][0]["resource_id"], "pengiriman")
            self.assertEqual(result["sources"][0]["revision"], "2026-12-01")
            self.assertEqual(result["snapshot_sha256"], preview["snapshot_sha256"])
        with atlas.database() as db:
            db.execute("UPDATE collections SET documents='{}'")
        self.api("/ask", {"id": saved["id"], "query": "hari kirim"}, 503)

    def test_package_is_read_only_and_can_be_explicitly_reimported(self):
        files = template()
        saved = self.api("/save", {"kind": "package", "archive": archive(files)})
        ident = saved["id"]
        files["manifest.json"]["provenance"]["revision"] = "versi-2"
        files["resources/pengiriman.md"] = "# Jadwal pengiriman\nSetiap Rabu."
        data = {"kind": "package", "archive": archive(files)}
        self.api("/inspect", data)
        self.api("/save", data, 409)
        self.api("/save", dict(data, id=ident, revision=1), 403)
        raw = atlas.package.example_zip()
        for headers in [f"X-Atlas-Id: {ident}\r\nX-Atlas-Revision: 1\r\n",
                        f"X-Atlas-Id: {ident}\r\n", "X-Atlas-Revision: 1\r\n"]:
            response = Request("POST", "/api/rags/save", "127.0.0.1:4141",
                               body=raw, mime="application/zip", extra_headers=headers)
            self.assertTrue(response.wfile.getvalue().startswith(b"HTTP/1.0 403"))
        self.assertEqual(self.api()["items"], saved["items"])
        self.assertIn("Selasa", self.api("/ask", {"id": ident, "query": "hari kirim"})["answer"])
        self.api("/delete", {"id": ident, "revision": 1})
        replacement = self.api("/save", data)["id"]
        self.assertNotEqual(replacement, ident)
        self.api("/ask", {"id": ident, "query": "hari kirim"}, 404)
        self.assertIn("Rabu", self.api("/ask", {"id": replacement, "query": "hari kirim"})["answer"])

    def test_ambiguous_alias_and_ownership(self):
        files = template()
        manifest, concepts, mappings = (files[p] for p in atlas.package.FILES)
        manifest["resources"].append(dict(resource_id="libur", path="resources/libur.md", title="Libur"))
        files["resources/libur.md"] = "# Jadwal pengiriman\nKhusus liburan setiap Minggu."
        concepts["concepts"].append(dict(concept_id="GC-002", label="Libur", aliases=["Hari Kirim"],
                                         scope="Khusus liburan", canonical_owner="libur"))
        mappings["mappings"].extend([dict(concept_id="GC-002", target_id="libur", role="canonical-owner"),
                                     dict(concept_id="GC-001", target_id="libur", role="supporting")])
        ident = self.api("/save", {"kind": "package", "archive": archive(files)})["id"]
        with patch.dict("os.environ", QV_COMPASS_MODEL="test"), patch("atlas.retrieval.generate") as model:
            result = self.api("/ask", {"id": ident, "query": "hari kirim"})
            self.assertEqual(result["mode"], "ambiguous")
            self.assertEqual(result["sources"], [])
            self.assertIn("GC-001", result["answer"])
            self.assertIn("GC-002", result["answer"])
            model.assert_not_called()
        first = self.api("/ask", {"id": ident, "query": "GC-001"})
        self.assertEqual(first["supporting"], ["libur"])
        self.assertIn("Selasa", first["answer"])
        self.assertNotIn("Minggu", first["answer"])
        self.assertIn("Minggu", self.api("/ask", {"id": ident, "query": "GC-002"})["answer"])

    def test_qualified_concept_can_return_relevant_supporting_evidence(self):
        files = template()
        manifest, concepts, mappings = (files[p] for p in atlas.package.FILES)
        manifest["resources"].append(dict(resource_id="libur", path="resources/libur.md", title="Libur"))
        files["resources/libur.md"] = "# Pengecualian jadwal pengiriman\nJadwal pengiriman saat libur khusus Rabu."
        mappings["mappings"].append(dict(concept_id="GC-001", target_id="libur", role="supporting"))
        ident = self.api("/save", {"kind":"package","archive":archive(files)})["id"]
        bare = self.api("/retrieve", {"id":ident,"query":"GC-001"})
        self.assertEqual([s["resource_id"] for s in bare["sources"]], ["pengiriman"])
        qualified = self.api("/retrieve", {"id":ident,"query":"Jadwal pengiriman saat libur"})
        self.assertEqual(qualified["concept_id"], "GC-001")
        self.assertEqual([s["resource_id"] for s in qualified["sources"]], ["pengiriman","libur"])
        self.assertIn("Rabu", qualified["sources"][1]["evidence"])

    def test_reject_invalid_archives_without_writing(self):
        doc = "resources/pengiriman.md"
        def invalid():
            yield "bad zip"
            for name in atlas.package.FILES:
                files = template()
                del files[name]
                yield archive(files)
            for path, text in [("../other.md", "extra"), ("resources/x.md", "extra"),
                               ("script.py", "wrong"), (doc, b"\xff"), (doc, "# Kosong"),
                               ("manifest.json", '{"id":1,"id":2}')]:
                yield archive({**template(), path: text})
            for idx, change in [(0, {"id": "atlas-compass"}), (0, {"unknown": 1}),
                                (0, {"provenance": {"source": "x"}}), (0, {"resources": []}),
                                (1, {"schema_version": "2.0.0"}), (2, {"mappings": []})]:
                files = template()
                files[atlas.package.FILES[idx]].update(change)
                yield archive(files)
            for target, value in [("role", "unknown"), ("role", "supporting"), ("target_id", "bad")]:
                files = template()
                files[atlas.package.FILES[2]]["mappings"][0][target] = value
                yield archive(files)
            for index, field in enumerate(["resources", "concepts", "mappings"]):
                files = template()
                files[atlas.package.FILES[index]][field] *= 2
                yield archive(files)
        for i, encoded in enumerate(invalid()):
            with self.subTest(case=i):
                for route in ("/inspect", "/save"):
                    self.api(route, {"kind": "package", "archive": encoded}, 400)
        self.assertFalse(atlas.DATABASE.exists())

    def test_pre_package_documents_remain_readable(self):
        ident = self.api("/save", self.docs)["id"]
        originals = {f["name"]: f["text"] for f in self.docs["files"]}
        with atlas.database() as db:
            db.execute("DROP TABLE packages")
            db.execute("UPDATE collections SET documents=?", (json.dumps(originals),))
        profile = next(item for item in self.api()["items"] if item["id"] == ident)
        self.assertEqual(profile["category"], "atlas-managed")
        self.assertEqual(profile["capabilities"], {"ask": True, "retrieve": True})
        question = {"id": ident, "query": "Produksi Zolara"}
        self.assertIn("715", self.api("/ask", question)["answer"])
        self.api("/save", {"id": ident, "kind": "documents", "name": "Baru"}, 403)
        self.assertEqual(self.api("/ask", question)["sources"][0]["path"], "mesin.md")

    def test_imports_above_former_size_limits(self):
        large = "a" * (7 * 1024 * 1024) + "\n\n# Penanda\nZirawan ditemukan."
        saved = self.api("/save", dict(self.docs, files=[{"name": "besar.md", "text": large}]))
        answer = self.api("/ask", {"id": saved["id"], "query": "Zirawan"})
        self.assertIn("ditemukan", answer["answer"])
        files = template()
        files["resources/pengiriman.md"] = large
        files["manifest.json"] = (" " * 600000) + json.dumps(files["manifest.json"])
        buf = BytesIO()
        with ZipFile(buf, "w") as z:
            for path, value in files.items():
                z.writestr(path, json.dumps(value) if isinstance(value, dict) else value)
        raw = buf.getvalue()
        preview = self.api("/inspect", {"archive": b64encode(raw).decode()})
        for route in ("inspect", "save"):
            response = Request("POST", "/api/rags/"+route, "127.0.0.1:4141", body=raw,
                               mime="application/zip").wfile.getvalue()
            self.assertTrue(response.startswith(b"HTTP/1.0 200"), response[:300])
            data = json.loads(response.split(b"\r\n\r\n", 1)[1])
            if route == "inspect":
                self.assertEqual(data, preview)
        self.assertIn("ditemukan", self.api("/ask", {"id": data["id"], "query": "Zirawan"})["answer"])

    def test_empty_shelf_can_add_and_remove_a_collection(self):
        with patch("atlas.retrieval.ROOT", atlas.DATABASE.parent):
            self.assertEqual(self.api()["items"], [])
            saved = self.api("/save", self.docs)
            self.assertEqual([item["name"] for item in saved["items"]], ["Pabrik"])
            self.assertEqual(self.api("/delete", {"id": saved["id"]})["items"], [])
