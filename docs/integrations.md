# Integrasi dan skenario penerimaan

> Kontrak versi lokal: koleksi terdaftar bersifat hanya-baca; pengguna dapat menambah, memilih, bertanya dan menghapus koleksi pribadi, bukan mengeditnya.

## Versi bawaan

[Server lokal](../serve.py) menyajikan antarmuka dan melayani [koleksi Atlas](../atlas/__init__.py). Main Agent memproses perintah lokal dan mengirim pertanyaan ke koleksi terpilih melalui `POST /api/rags/ask`. Untuk klien yang hanya memerlukan bukti lokal, `POST /api/rags/retrieve` tidak memanggil model. Layanan terhubung dapat memakai retrieval atau answer sesuai [kontrak connector](external-rag.md); profil lama hanya answer.

## Atlas Compass

[Atlas Compass](../atlas/atlas-compass/README.md) menjadi satu-satunya RAG bawaan. Lihat [alur kerja](logic-flow.md) untuk pembagian tanggung jawab browser, server dan layanan model opsional.

[UI Atlas](../atlas/ui.js) membaca profil lewat `GET /api/rags`, termasuk kategori serta kemampuan API dari profil connector atau jenis koleksi lama. Atlas-managed RAG mencakup Compass, paket dan impor cepat; External RAG menyambungkan layanan independen tanpa mewajibkan format paket. REST native, MCP, dan custom adapter mendukung koneksi lokal dan HTTPS remote yang diizinkan operator. Capability hulu menentukan retrieval/answer. Formulir hanya menambah koleksi lewat `POST /api/rags/save`. `POST /api/rags/delete` menghapus koleksi pengguna. Server menentukan sumber dari ID yang terdaftar. Klien tidak bisa memilih lokasi berkas pada server.

## Integrasi pilihan pengguna

Penambahan RAG dilakukan langsung melalui UI. Ruang Tools ditunda dan tidak menyediakan pemasangan/eksekusi CLI.

- [Hubungkan RAG ke Atlas](atlas-rag.md) menjelaskan impor dokumen; [kontrak External RAG](external-rag.md) membahas metode koneksi, mode, autentikasi dan mapping.
- [Status Tools](tools.md) menjelaskan target integrasi CLI yang dikustomisasi pengguna, bukan tutorial yang sudah dapat dijalankan.

Simpan dokumen privat dan kredensial di luar direktori `public/`. Untuk penggunaan bersama, batasi akses berdasarkan pengguna dan proyek di server sebelum mengambil data atau menjalankan alat.

## Skenario penerimaan

Pisahkan dua jenis pengujian:

- **Konektivitas:** gunakan koleksi tambahan sebagai subjek impor (Paket Atlas/Impor cepat) atau layanan independen sebagai subjek koneksi (REST, MCP, adapter; lokal atau remote). Periksa registrasi, capability, request/response, pemilihan profil dan hapus/putuskan koneksi. Catat simulasi terpisah dari layanan produksi; jangan menilai akurasi retrieval atau jawaban provider sebagai kualitas Quo Vadis.
- **Perilaku Quo Vadis:** gunakan Atlas Compass sebagai baseline tunggal untuk pengujian retrieval, relevansi, konteks, sitasi, abstention dan generasi lokal opsional. Fixture sintetis tetap digunakan untuk validasi kontrak, security, isolation dan error handling. Provider tidak bertanggung jawab atas bug pada kontrak, connector atau pemrosesan lokal Quo Vadis.

| Tahap | Uji | Hasil yang diharapkan |
| --- | --- | --- |
| Sekarang | Impor [contoh paket](format-rag.md). Tanyakan `hari kirim`. | Jawaban merujuk `pengiriman.md`. Jika pemilik utama dihapus dari pemetaan, impor gagal dan koleksi lama tetap dapat dipakai. |
| Sekarang | Buka buku Atlas dan tambah RAG dari dokumen. | Profil koleksi tersedia tanpa perubahan kode dan dapat dipilih dari Main Agent. |
| Sekarang | Tambahkan layanan RAG HTTP lokal dengan kontrak lama; coba retrieval lalu putuskan koneksi. | Profil external, ask tersedia, retrieve ditolak (422); penghapusan tidak mengubah layanan asal. |
| Sekarang | Tambahkan fixture REST native, MCP dan adapter. | Request/response sesuai capability; mode tidak didukung ditolak; respons rusak atau kosong tidak dialihkan ke koleksi lain; Atlas Compass tetap dapat digunakan. |
| Sekarang | Buka Tools dari menu atau #tools; buka Monitoring via kucing. | Tools hanya menampilkan UNDER CONSTRUCTION tanpa peluncur. Monitoring terpisah masih menampilkan daftar domain lokal manual. |
| Sekarang | Tanyakan cara menambahkan domain. | Jawaban merujuk bagian [Menambahkan domain ke monitoring](panduan.md#menambahkan-domain-ke-monitoring). |
| Sekarang | Tanyakan isi catatan pribadi. | Jawaban membatasi diri pada dokumentasi penggunaan. |
| Sekarang | Ajukan pertanyaan di luar dokumentasi. | Jika bukti tidak cukup, tidak ada sumber yang diklaim. |
| Dengan model | Hentikan layanan model lokal. | Petikan sumber tetap terbaca dan mode cadangan ditampilkan. |
| Dengan integrasi opsional | Hentikan layanan tambahan. | Panel terkait menjelaskan gangguan. Atlas Compass dan fitur lokal tetap berfungsi. |

## Dasar kontrak paket

Acuan desain adalah `k41-core/k41-atlas/atlas-seo` pada revisi `89644bb7`. Tabel ini membandingkan tanggung jawab artefak dengan [format paket Atlas v1](format-rag.md). Quo Vadis dapat berjalan tanpa checkout tersebut.

| Artefak acuan | Pola yang dipakai di Quo Vadis |
| --- | --- |
| `manifest.json`, `src/artifact_contract.py` | Identitas, versi skema, asal, jumlah dan hash dipisahkan. Pengguna menetapkan sumber dan revisi. Quo Vadis menghitung jumlah dan SHA-256. |
| `knowledge/concepts.json`, `knowledge/concept-mappings.json` | Identitas konsep stabil, cakupan jelas dan relasi bertipe ke pemilik utama, sumber pendukung atau rujukan silang. |
| `indexes/concept-lookup.json` | Indeks hasil olahan memisahkan pencarian ID dari label dan mempertahankan ambiguitas alias. Quo Vadis membentuk indeks saat diperlukan. |
| `map-manifest.json`, `public-derived/manifest.json` | Jaga keterkaitan revisi dan sumber. Quo Vadis menyertakan ID dokumen, revisi, lokasi baris dan petikan dari Markdown. |
| `retrieval-v2/entry.json`, `retrieval-efficiency.md`, `synchronization.md` | Cek identitas sebelum pencarian teks. Periksa kesesuaian snapshot sebelum menjawab dan batasi jumlah petikan yang dikirim ke model. |

Atlas SEO memisahkan data sumber dari banyak artefak turunan seperti peta, indeks dan rekaman JSONL. Jumlahnya mengikuti koleksi. Untuk pemakaian lokal, Quo Vadis menetapkan sendiri tiga JSON wajib, 1–20 Markdown, satu pemilik per konsep dan versi `1.0.0`. Pengguna tidak perlu mengunggah indeks, peta atau kode. Paket ini tidak menerima ekspor asli Atlas SEO secara langsung. Tidak ada isi koleksi tersebut yang disertakan.

`GET /api/rags/format.md` menyajikan panduan sebagai teks. `GET /api/rags/template.zip` memberikan contoh fiktif. `POST /api/rags/inspect` menerima `{"archive":"<ZIP dalam Base64>"}` dan mengembalikan profil, jumlah, daftar jalur dan hash tanpa menyimpan. Untuk membuat koleksi, kirim data yang sama beserta `"kind":"package"` ke `POST /api/rags/save`. Klien juga dapat mengirim ZIP langsung dengan Content-Type application/zip. Server memeriksa ulang ZIP dan membuat koleksi serta metadata dalam satu transaksi. Operasi simpan dengan field `id` atau `revision` (JSON) atau header lama X-Atlas-Id/X-Atlas-Revision (ZIP) ditolak HTTP 403. Nama atau ID paket bentrok ditolak HTTP 409; tidak ada penimpaan.
