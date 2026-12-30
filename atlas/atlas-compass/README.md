# Atlas Compass

## Apa itu Atlas Compass?

Atlas Compass adalah satu-satunya RAG bawaan Quo Vadis. Ia membantu pengguna memahami penggunaan dan kustomisasi Quo Vadis serta membantu AI dan pengembang memahami, mengembangkan dan memelihara sistem berdasarkan dokumentasi publik. Ia bukan sumber keputusan governance internal atau bukti kemampuan agent otonom. Buka Main Agent dan ajukan pertanyaan dalam bahasa Indonesia. Di buku Atlas, tombol **Tanya Atlas Compass** membuka percakapan yang sama.

## Lokasi sumber pengetahuan RAG Atlas Compass

[Manifest](manifest.json) mendaftarkan profil ini dan enam panduan dari `docs/`. [Panduan](../../docs/panduan.md) menjelaskan penggunaan sehari-hari. [Arsitektur](../../docs/architecture.md) dan [logic flow](../../docs/logic-flow.md) menjelaskan komponen serta aliran data. [Integrasi RAG](../../docs/atlas-rag.md), [format paket](../../docs/format-rag.md) dan [integrasi tool](../../docs/tools.md) berisi aturan dan tutorial.

Hanya sumber yang terdaftar dalam manifest menjadi korpus; dokumen governance internal, dokumen proyek lain, data monitoring, riwayat, catatan pribadi dan kredensial tidak termasuk dalam indeks. Hanya masukkan informasi yang boleh dibaca pengguna Quo Vadis ke dalam sumber terdaftar.

## Cara memperbarui pengetahuan dan indeks Atlas Compass

Pengembang proyek dapat memperbarui dokumen terdaftar dalam repositori, bukan lewat menu edit RAG pengguna. Pengguna tidak dapat mengedit atau menghapus Compass melalui Atlas. Gunakan judul Markdown yang spesifik dan tulis jawaban singkat atau langkah utama tepat di bawahnya. Simpan berkas lalu ajukan pertanyaan lagi. Server memeriksa isi pada setiap pertanyaan dan membangun ulang indeks di memori saat teks berubah. Untuk perubahan dokumentasi yang dipublikasikan, perbarui `provenance.revision` di manifest; jawaban juga menyertakan `snapshot_sha256` yang dihitung dari sumber dan metadata aktual. Revisi adalah label publikasi, bukan hash commit.

Untuk menambah rujukan pada panduan bawaan, daftarkan jalur Markdown di `resources` pada [manifest](manifest.json), lalu perbarui [konsep](knowledge/concepts.json) dan [pemetaan](knowledge/concept-mappings.json). Setiap sumber memerlukan setidaknya satu relasi. Untuk dokumen pribadi, gunakan [Atlas → Tambah RAG](../../docs/atlas-rag.md) agar data tetap terpisah dari panduan.

## Pencarian, jawaban dan sitasi

Atlas Compass mendahulukan ID, label atau alias yang cocok persis. Jika ada beberapa konsep yang cocok, ketik ID yang sesuai. Untuk pertanyaan bebas, Compass mencocokkan kata dalam pertanyaan dengan judul dan isi bagian dokumen. Judul mendapat bobot lebih besar. Blok kode tidak dipakai untuk pemeringkatan. Mode **Petikan sumber** memilih teks dari sumber yang paling sesuai. Mode **Model lokal** menggunakan kutipan terpilih sebagai konteks untuk menyusun jawaban. Nomor dalam kurung siku merujuk ke sumber di bawah jawaban.

Buka setiap rujukan untuk memeriksa nama berkas, judul, nomor baris dan isi bagian saat pertanyaan diajukan. Periksa dukungan sumber sebelum mengikuti saran model. Bila bukti kurang, gunakan kata yang lebih spesifik, misalnya “integrasi tool CLI” atau “alur pertanyaan Atlas Compass”.

## Cara mengaktifkan model lokal

Siapkan layanan model di komputer yang sama. Jalankan server Quo Vadis dengan variabel lingkungan `QV_COMPASS_MODEL` berisi nama model pada layanan tersebut. Variabel `QV_COMPASS_PORT` menentukan port layanan dan bernilai 11434 secara bawaan.

```sh
QV_COMPASS_MODEL=nama-model QV_COMPASS_PORT=11434 python3 serve.py
```

Layanan harus menerima JSON di `POST http://127.0.0.1:<port>/v1/chat/completions` dengan kolom `model`, `messages`, `temperature` dan `stream`. Hasil harus tersedia di `choices[0].message.content` dan memakai nomor sumber yang valid. Tidak ada model atau layanan yang diinstal otomatis. Untuk kembali ke mode petikan, jalankan ulang server tanpa variabel model.

## Jika model atau server tidak tersedia

Jika model lokal tidak merespons atau nomor rujukannya tidak valid, Atlas Compass menampilkan petikan sumber dan menandai mode cadangan. Jika server Quo Vadis mati atau dokumen sumber tidak dapat dibaca, periksa proses `python3 serve.py` dan berkas di `docs/`. Saat membuka HTML langsung, buku dan perintah lokal masih berfungsi. Tanya jawab memerlukan server.
