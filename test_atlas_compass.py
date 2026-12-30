"""Atlas Compass acceptance tests. The optional model is simulated."""
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from atlas import retrieval as compass


@patch.dict("os.environ", QV_COMPASS_MODEL="")
class Documentation(unittest.TestCase):
    def test_topic_routing_and_sources(self):
        for query, filename, phrase in [
            ("Apa itu Atlas Compass?", "atlas/atlas-compass/README.md", "RAG bawaan"),
            ("format RAG", "format-rag.md", "4–23"),
            ("Berapa jumlah file untuk RAG?", "format-rag.md", "4–23"),
            ("Variable apa saja untuk RAG?", "format-rag.md", "schema_version"),
            ("Gimana arsitektur Quo Vadis?", "architecture.md", "Server Python"),
            ("Jelaskan logic flow Quo Vadis.", "logic-flow.md", "switchRoom"),
            ("Bagaimana alur kerja Atlas Compass?", "logic-flow.md", "POST /api/rags/ask"),
            ("Bagaimana cara integrasi RAG sendiri ke Atlas?", "atlas-rag.md", "Tambah RAG"),
            ("Cara gua integrasiin tools sendiri", "tools.md", "#programs"),
            ("Bagaimana menambahkan tool sendiri?", "tools.md", "openPanel"),
            ("Cara tambah domain", "panduan.md", "kucing"),
            ("Cara pindah room", "panduan.md", "#main-agent"),
            ("Cara menulis prompt", "panduan.md", "Shift + Enter"),
            ("cara menjalankan Quo Vadis lokal", "panduan.md", "python3 serve.py"),
            ("apa isi catatan gua?", "panduan.md", "tidak bisa membaca"),
        ]:
            with self.subTest(query=query):
                answer = compass.ask_compass(query)
                self.assertEqual(answer["mode"], "extract")
                self.assertIn(phrase, answer["answer"])
                self.assertIn("[1]", answer["answer"])
                self.assertEqual(answer["sources"][0]["path"], filename if "/" in filename else "docs/"+filename)
                self.assertLessEqual(len(answer["sources"]), 3)
                for src in answer["sources"]:
                    lines = (compass.ROOT/src["path"]).read_text().splitlines()
                    self.assertEqual(src["excerpt"], "\n".join(lines[src["start"]-1:src["end"]]))

    def test_read_only_collection_guidance(self):
        for query in ["edit RAG", "ubah RAG", "update RAG", "cara edit metadata RAG",
                      "cara mengubah endpoint RAG", "Bagaimana memperbarui paket Atlas?"]:
            with self.subTest(query=query):
                result = compass.ask_compass(query)
                self.assertEqual(result["mode"], "extract")
                self.assertIn("tidak dapat diedit", result["answer"])
                self.assertTrue(all(s["revision"] == compass.compass_meta()[0]["provenance"]["revision"] for s in result["sources"]))
                self.assertRegex(result["snapshot_sha256"], r"^[a-f0-9]{64}$")
                self.assertNotIn("Koleksi → Ubah", result["answer"])

    def test_two_topics_keep_separate_citations(self):
        for query, files in [
            ("Arsitektur dan logic flow Quo Vadis", ["architecture.md", "logic-flow.md"]),
            ("Cara integrasi RAG dan tools sendiri", ["atlas-rag.md", "tools.md"]),
        ]:
            result = compass.ask_compass(query)
            self.assertEqual([s["path"] for s in result["sources"]], ["docs/"+f for f in files])
            self.assertIn("[1]", result["answer"])
            self.assertIn("[2]", result["answer"])

    def test_no_evidence_no_model_call(self):
        with patch.dict("os.environ", QV_COMPASS_MODEL="test"), patch.object(compass, "generate") as model:
            for query in ["Siapa presiden Indonesia?", "Harga bitcoin?", "cari IndexNow", "Apa itu Atlas SEO?"]:
                result = compass.ask_compass(query)
                self.assertEqual(result["mode"], "insufficient")
                self.assertEqual(result["sources"], [])
            model.assert_not_called()

    def test_refresh_and_scope(self):
        root = compass.ROOT
        with TemporaryDirectory() as folder, patch.object(compass, "ROOT", Path(folder).resolve()):
            for path in ("atlas/atlas-compass", "docs"):
                shutil.copytree(root/path, compass.ROOT/path)
            guide = compass.ROOT/"docs/panduan.md"
            extra = guide.with_name("private.md")
            extra.write_text("# RahasiaXyz\nJangan indeks saya")
            for version in ["lama", "baru"]:
                guide.write_text("# Contoh\nVersi " + version + "\n```sh\n# rahasiaxyz\n```\n")
                self.assertEqual(compass.ask_compass("contoh")["answer"], "Versi " + version + " [1]")
                self.assertEqual(compass.ask_compass("rahasiaxyz")["sources"], [])
            guide.unlink()
            with self.assertRaises(ValueError):
                compass.load_index()
            guide.symlink_to(extra)
            with self.assertRaises(ValueError):
                compass.load_index()


@patch.dict("os.environ", QV_COMPASS_MODEL="test", QV_COMPASS_PORT="11434")
@patch("atlas.retrieval.HTTPConnection")
class LocalGenerator(unittest.TestCase):
    def test_model_context_and_citations(self, connection):
        response = connection.return_value.getresponse.return_value
        response.status = 200
        for answer, mode in [("Gunakan server Python [1]", "model"),
                             ("TIDAK_CUKUP", "insufficient"),
                             ("Tidak ada rujukan", "fallback"), ("Rujukan keliru [9]", "fallback")]:
            response.read.return_value = json.dumps({"choices": [{"message": {"content": answer}}]}).encode()
            result = compass.ask_compass("Arsitektur Quo Vadis")
            self.assertEqual(result["mode"], mode)
            if mode == "model":
                self.assertEqual(result["answer"], answer)
            elif mode == "fallback":
                self.assertIn("Server Python", result["answer"])
            else:
                self.assertEqual(result["sources"], [])
        connection.assert_called_with("127.0.0.1", 11434, timeout=15)
        payload = json.loads(connection.return_value.request.call_args.args[2])
        context, question = payload["messages"]
        self.assertIn("[1] Arsitektur Quo Vadis", context["content"])
        self.assertIn("Server Python", context["content"])
        self.assertEqual(question["content"], "Arsitektur Quo Vadis")

    def test_unavailable_model(self, connection):
        connection.return_value.request.side_effect = TimeoutError
        result = compass.ask_compass("Jelaskan logic flow")
        self.assertEqual(result["mode"], "fallback")
        self.assertIn("switchRoom", result["answer"])
        connection.return_value.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
