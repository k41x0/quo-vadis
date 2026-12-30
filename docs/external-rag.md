# Kontrak integrasi External RAG

[← Tambah RAG ke Atlas](atlas-rag.md)

External RAG memakai pendekatan hybrid: REST native atau MCP menyediakan akses mengikuti kontrak, sedangkan custom adapter memetakan JSON layanan yang sudah ada. Atlas tidak menentukan format knowledge base, indeks atau model di layanan independen. Ketiga connector menggunakan profil koleksi hanya-baca; memutuskan koneksi tidak mengirim operasi hapus ke layanan asal.

## Batas tanggung jawab External RAG

Penyedia External RAG bertanggung jawab atas pengetahuan, query understanding, indexing, pemilihan evidence, ranking dan jawaban yang dihasilkannya. Quo Vadis bersifat RAG-agnostic: mengelola registrasi, koneksi, autentikasi yang didukung, validasi format respons, batas konteks lokal, isolasi dan penanganan gangguan. Respons provider yang valid secara format belum tentu benar atau relevan secara semantik. Quo Vadis tidak mengubah knowledge atau memperbaiki retrieval internal provider. Kegagalan provider tidak boleh memicu pengalihan otomatis ke koleksi lain.

Saat Quo Vadis sendiri memilih evidence atau menyusun jawaban (mesin Atlas-managed atau model lokal opsional), pemrosesan lokal itu tetap tanggung jawab Quo Vadis; akurasi isi dokumen impor tetap tanggung jawab pemilik sumber. Untuk menguji kualitas retrieval dan perilaku RAG Quo Vadis gunakan [Atlas Compass](../atlas/atlas-compass/README.md#evaluasi-retrieval-compass); layanan independen hanya subjek uji integrasi dan konektivitas.

## Metode integrasi External RAG

Di **Atlas → + Tambah RAG → External RAG**, pilih REST native v1, MCP Streamable HTTP, Custom adapter JSON atau Layanan lokal (kontrak lama). Isi nama dan endpoint yang kamu percayai. REST melakukan pemeriksaan capability dan MCP memeriksa tool yang dipilih sebelum menyimpan. Custom adapter memvalidasi mapping saat menyimpan dan memvalidasi respons saat pertama digunakan. Satu koleksi hanya memakai satu endpoint dan tidak akan beralih otomatis ke connector lain jika gagal.

### Retrieval Mode dan Answer Mode

Retrieval Mode mengambil bukti terstruktur (`title`, `evidence`) dari External RAG tanpa meminta jawaban generatif. Atlas menerapkan batas konteks 500–6.000 karakter terformat, maksimum tiga passage utuh. `POST /api/rags/retrieve` tidak memanggil LLM lokal. Saat menggunakan `/api/rags/ask`, Atlas menggunakan retrieval terlebih dahulu jika didukung, lalu menampilkan petikan atau memakai model lokal opsional. Answer Mode mengambil jawaban dan label sumber dari layanan; Atlas tidak memanggil model kedua. Jika kedua kemampuan tersedia, pilih mode di Main Agent atau kirim `external_mode: "ask"` atau `"retrieve"` pada endpoint ask. Bukti kosong atau jawaban tanpa sumber ditandai sebagai insufficient. Penggunaan model di layanan independen tidak diketahui Atlas; batas karakter bukan ukuran token dan retrieval lokal tidak membuktikan bahwa layanan eksternal bebas LLM.

## REST native v1

REST native memakai satu endpoint POST JSON dengan field `version: "1.0"` dan `operation`: `capabilities`, `retrieve` atau `ask`. Saat mendaftar, Atlas mengirim:

```json
{"version":"1.0","operation":"capabilities"}
```

Respons HTTP 200 (Content-Type application/json) menyatakan capability hulu. Minimal satu bernilai true.

```json
{"version":"1.0","capabilities":{"ask":true,"retrieve":true}}
```

Untuk retrieval, Atlas mengirim pertanyaan tunggal dan batas konteks:

```json
{"version":"1.0","operation":"retrieve","query":"Kapan jadwal kirim?","context_budget_chars":1000}
```

```json
{"version":"1.0","sources":[{"title":"Panduan kirim · revisi 1","evidence":"Pengiriman setiap Selasa."}]}
```

Untuk answer, permintaan berisi `version`, `operation: "ask"` dan `query`; respons:

```json
{"version":"1.0","answer":"Setiap Selasa.","sources":["Panduan kirim · revisi 1"]}
```

Jika tidak ada bukti, kembalikan daftar sources kosong (dan answer kosong untuk ask). Atlas memvalidasi format, tidak memverifikasi fakta dari penyedia secara independen. Tambahkan profil lewat UI atau `POST /api/rags/save` dengan `kind: "service"`, `name`, `endpoint`, dan `connector: {"type":"rest"}`.

## MCP Streamable HTTP

MCP menggunakan endpoint Streamable HTTP dengan versi eksplisit 2026-07-28 (stateless) atau versi handshake 2025-11-25/2025-06-18. Atlas memakai `tools/list` untuk menemukan nama tool yang kamu pilih dan `tools/call` untuk menjalankannya. Respons HTTP JSON atau SSE request-scoped didukung. Untuk versi handshake, Atlas melakukan initialize, initialized dan penutupan sesi apabila ID tersedia. Tidak ada eksekusi stdio, instalasi server, sampling, elicitation, background event stream, MCP Apps atau akses tool umum. Versi lain dan protokol HTTP+SSE lama belum didukung. Rujukan protokol: [2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports) dan [2025-06-18](https://modelcontextprotocol.io/specification/2025-06-18/basic/transports).

Pilih satu atau dua nama tool berbeda yang memang dikhususkan untuk pencarian atau jawaban read-only. Tool harus mengiklankan `annotations.readOnlyHint: true` dan inputSchema object dengan properti `query` string; hanya query boleh menjadi parameter wajib. Hint bukan jaminan keamanan: operator harus memercayai implementasi tool. Atlas memeriksa ulang tool yang dipilih sebelum setiap panggilan, tidak menjalankan tool yang ditemukan secara otomatis. Tool menerima `{"query":"Kapan jadwal kirim?"}` dan memberikan `structuredContent` (atau satu text block berisi JSON) mengikuti bentuk sumber dan jawaban REST di atas tanpa kewajiban field version. Batas bukti tetap diterapkan di Atlas.

Contoh field connector pada API save:

```json
{"type":"mcp","protocol":"2026-07-28","tools":{"retrieve":"search_knowledge","ask":"answer_knowledge"}}
```

Gunakan versi yang benar-benar disediakan server, bukan menebak versi atau menjalankan fallback otomatis. Jika versi tidak cocok, registrasi gagal tanpa menyimpan profil. Hanya nama tool eksplisit yang digunakan, bukan tool hasil instruksi dari model.

## Custom adapter JSON

Custom adapter JSON menghubungkan REST API yang sudah memiliki format berbeda tanpa menjalankan skrip atau kode. Pilih Custom adapter JSON pada formulir dan masukkan mapping operasi. Semua operasi memakai POST ke endpoint tetap yang sama. Mapping `query_field` dan opsional `budget_field` menentukan field request tingkat atas; `sources`, `title`, `evidence`, serta `answer` berupa jalur key objek seperti `/result/hits`. Tidak ada wildcard, ekspresi, array index, URL dinamis, header dinamis atau eksekusi kode. Untuk format lain, jalankan service bridge sendiri yang memenuhi kontrak.

Misalnya layanan menerima `{"question":"...","limit_chars":1000}` lalu mengembalikan `{"result":{"hits":[{"name":"Guide","text":"Pengiriman Selasa."}]}}`. Mapping yang ditempel ke UI:

```json
{
  "retrieve": {
    "query_field": "question",
    "budget_field": "limit_chars",
    "sources": "/result/hits",
    "title": "/name",
    "evidence": "/text"
  }
}
```

Untuk answer saja, misalnya `{"reply":"Pengiriman Selasa.","refs":["Guide"]}`, gunakan `{"ask":{"query_field":"question","answer":"/reply","sources":"/refs"}}`. Bila refs berisi objek, tambahkan `title` yang menunjuk ke label dalam setiap objek. Dua operasi dapat didaftarkan bila endpoint mendukung kedua mapping. API save menggunakan `connector: {"type":"adapter","operations":<mapping>}` dengan objek mapping, bukan string. Mapping yang valid tidak membuktikan provider sedang online; coba pertanyaan setelah simpan. Field hilang atau respons tak valid gagal dengan 502 tanpa fallback.

## Koneksi remote dan autentikasi

Alamat eksternal hanya diterima untuk connector baru melalui HTTPS port 443 yang diizinkan eksplisit oleh operator server. HTTP tetap terbatas pada localhost/127.0.0.1 port 1024–65535 selain port Quo Vadis. URL tidak boleh memuat kredensial, query, fragmen, traversal path, atau redirect. Operator mengatur variabel lingkungan `QV_RAG_REMOTE_ENDPOINTS` sebagai JSON dengan key URL lengkap, IP publik IPv4 yang dipin, dan nama variabel opsional untuk token Bearer. Contoh berikut sengaja memakai placeholder IP yang tidak valid; ganti dengan endpoint dan IP publik yang benar-benar dikuasai serta tepercaya.

```sh
export QV_RAG_REMOTE_ENDPOINTS='{"https://rag.example.com/rag":{"ip":"PUBLIC_IPV4","token_env":"QV_RAG_TOKEN_MY_RAG"}}'
# Isi QV_RAG_TOKEN_MY_RAG melalui konfigurasi rahasia lingkungan server.
python3 serve.py
```

IP harus publik, bukan loopback, privat, link-local, multicast atau reserved. Atlas terhubung ke IP yang dipin tanpa resolusi DNS runtime dan tetap memverifikasi sertifikat TLS untuk hostname URL. IP berubah berarti operator harus memperbarui allowlist. Token hanya dibaca dari environment server dan dikirim ke endpoint yang diizinkan, bukan disimpan dalam database atau diberikan ke browser. Jangan memasukkan credential ke nama, mapping, endpoint atau prompt. Autentikasi OAuth otomatis, private network remote, IPv6 remote, arbitrary proxy, dan multi-user access control belum didukung. Server Quo Vadis tetap loopback; layanan lokal juga harus tepercaya karena loopback bukan batas identitas pengguna.

## Batas kontrak dan pengujian

Maksimum query 500 karakter, respons HTTP/SSE 64 KiB per permintaan, maksimal 20 sumber; label maksimum 500 karakter, evidence 2.000 karakter per passage, answer 12.000 karakter. Connector memakai timeout socket maksimum 6 detik dan deadline 15 detik untuk satu operasi jaringan; model lokal opsional memakai batasnya sendiri. MCP memeriksa hingga lima halaman daftar tool. Tidak ada retry atau fallback ke RAG lain dan error upstream tidak diteruskan mentah ke UI. Pertanyaan saja dikirim, bukan riwayat lengkap atau koleksi lain.

`GET /api/rags` mengembalikan capability hulu dan ringkasan connector (tidak termasuk token atau mapping). Koleksi lama dengan `kind: "service"` tanpa connector tetap memakai kontrak [HTTP lokal](atlas-rag.md#kontrak-layanan-lokal) answer-only. Tes `python3 -B -m unittest test_external -v` menggunakan layanan fixture loopback untuk memeriksa jalur REST, MCP, adapter, kompatibilitas dan kesalahan. Pengujian fixture bukan sertifikasi semua provider atau jaminan kestabilan produksi remote.
