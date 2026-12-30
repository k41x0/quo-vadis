# Tambah RAG ke Atlas

[← Panduan penggunaan](panduan.md) · [Integrasi tool](tools.md)

## Cara menambahkan dan mengintegrasikan RAG sendiri ke Atlas

1. Buka [ruang Atlas](http://127.0.0.1:4141/#atlas) dan klik **+ Tambah RAG**.
2. Pilih **Paket Atlas** untuk mengatur sendiri konsep, alias dan sumber utama. Pilih **Impor cepat** untuk dokumen sederhana atau **Layanan lokal** untuk API RAG sendiri.
3. Unggah [ZIP sesuai aturan](format-rag.md) dan periksa profilnya. Untuk impor cepat atau layanan, isi nama koleksi, lalu pilih berkas atau masukkan alamat layanan. Klik **Simpan RAG**.
4. Di profil yang terbuka, klik **Tanya** diikuti nama koleksi. Pastikan nama di kanan atas Main Agent sudah sesuai, lalu kirim pertanyaan.

Pemasangan lewat UI langsung berlaku tanpa mengedit kode atau memulai ulang server. Atlas Compass tetap menjadi satu-satunya RAG bawaan. Setiap koleksi tambahan memakai sumber terpisah.

## Impor paket Atlas

Di formulir, pilih **Baca aturan lengkap** untuk melihat spesifikasi di tab baru. Klik **Unduh contoh ZIP** untuk mencoba paket terkecil. Buka arsip untuk mempelajari manifest, daftar konsep, relasi dan satu dokumen contoh. Lihat [variabel, jumlah berkas dan aturan impor](format-rag.md) sebelum membuat paket sendiri. Coba unggah contoh apa adanya. Pratinjau harus menunjukkan **Panduan Toko**, ID `atlas-toko`, 1 sumber, 1 konsep dan 1 relasi. Simpan lalu tanyakan “hari kirim” dan periksa kutipannya.

Paket yang sudah terdaftar tidak dapat diedit. Siapkan revisi paket di luar Atlas dan periksa ZIP lewat pratinjau sebelum menambah koleksi baru. Nama dan ID paket harus unik di antara koleksi aktif. Lihat [pilih atau hapus koleksi](#pilih-atau-hapus-koleksi). Jika impor gagal, periksa jalur dan pastikan pemilik konsep terdaftar di manifest serta pemetaan.

## Impor cepat dokumen Markdown atau teks

Atlas membuat satu konsep per nama berkas dan menetapkan dokumen itu sebagai pemilik utama. Judul berkas asli tetap terlihat di sitasi. Gunakan Paket Atlas untuk menambahkan alias atau menghubungkan satu konsep dengan beberapa sumber.

Gunakan 1–20 berkas UTF-8 dengan ekstensi `.md` atau `.txt`, tanpa batas byte tetap yang diberlakukan oleh implementasi lokal saat ini. Kapasitas praktis bergantung pada RAM dan ruang disk. Gunakan nama berkas yang berbeda. Susun tiap topik dengan judul yang jelas dan paragraf pendek. Untuk Markdown, letakkan jawaban di bawah judul. Kode dalam blok berpagar tidak ikut diperingkat.

Coba simpan contoh ini sebagai `pengiriman.md`, impor dengan nama koleksi **Pengiriman Cepat**, lalu kirim pertanyaan “Kapan jadwal pengiriman?” di Main Agent. Periksa nama berkas dan baris pada rujukan.

```md
# Jadwal pengiriman
Pengiriman pesanan dilakukan setiap Selasa pukul 09.00.
```

Impor membuat salinan dokumen. Perubahan pada berkas asli tidak otomatis terbaca; daftarkan koleksi baru bila diperlukan. Secara bawaan kamu mendapat petikan dari dokumen terpilih. Jika [model lokal](../atlas/atlas-compass/README.md#cara-mengaktifkan-model-lokal) sudah diaktifkan, model menerima pertanyaan dan bukti dari koleksi terpilih untuk menyusun jawaban.

## Sambungkan layanan RAG lokal

Untuk menambah layanan baru, pilih **Layanan lokal** dan isi alamat lengkap endpoint layananmu, misalnya `http://127.0.0.1:9000/ask`. Layanan harus berjalan di mesin server Quo Vadis. Gunakan HTTP, host `127.0.0.1` atau `localhost`, port 1024–65535 selain port Quo Vadis, dan jalur tanpa parameter. Alamat eksternal, kredensial di URL dan pengalihan tidak didukung. Endpoint RAG yang telah terdaftar tidak dapat diedit; buat koleksi layanan baru bila alamat berubah.

Saat menyimpan, Atlas memeriksa format alamat. Saat kamu bertanya, server mengirim satu permintaan POST JSON ke alamat itu. Layanan menerima pertanyaan seperti berikut.

```json
{"query":"Kapan jadwal pengiriman?"}
```

Balas dengan HTTP 200 dan objek JSON yang berisi jawaban serta daftar label sumber. Contoh respons berikut hanya menggambarkan format.

```json
{"answer":"Setiap Selasa pukul 09.00.","sources":["Panduan toko · Jadwal pengiriman · revisi 1"]}
```

Untuk hasil tanpa bukti, kirim `{"answer":"","sources":[]}`. Jawaban tanpa sumber tidak ditampilkan sebagai fakta. Batas waktu koneksi dan baca adalah 10 detik, ukuran respons maksimal 64 KiB. Jika layanan mati atau format respons salah, Main Agent menunjukkan gangguan. Pertanyaan tidak dialihkan ke koleksi lain.

## Pilih atau hapus koleksi

Buka **Atlas → Koleksi** atau klik nama sumber di kanan atas Main Agent. Pilih nama koleksi untuk membaca profilnya atau **Tanya** untuk menggunakannya. Draf dan pesan terpisah per koleksi selama tab terbuka. Memuat ulang aplikasi mengaktifkan Atlas Compass kembali. Koleksi pribadi tetap terdaftar.

### Edit RAG dan memperbarui paket Atlas

RAG terdaftar tidak dapat diedit di Quo Vadis, termasuk isi paket, dokumen, nama, deskripsi dan alamat layanan pada versi lokal ini. Tidak ada operasi update di UI atau API. Pengguna dapat membuat koleksi baru dengan nama dan ID paket unik atau menghapus koleksi lama secara eksplisit sebelum mendaftarkan ulang. Simpan berkas sumber dan siapkan serta periksa versi baru terlebih dahulu; penghapusan tidak dapat dibatalkan lewat UI. Layanan eksternal tetap mengelola datanya sendiri; Quo Vadis tidak menjamin isi layanan tidak berubah.

**Hapus** meminta konfirmasi lalu menghapus koleksi dari penyimpanan Quo Vadis. Berkas asli dan proses layanan tetap ada. Atlas Compass tidak dapat diedit atau dihapus oleh pengguna lewat Atlas; perubahan dokumentasi bawaan adalah tanggung jawab pengembang proyek.

## Penyimpanan dan akses

Koleksi pribadi, salinan dokumen dan konfigurasi layanan tersimpan di `.quo-vadis/atlas.sqlite3` pada komputer server. Lokasi itu berada di luar `public/` dan diabaikan Git. File database tidak dienkripsi oleh aplikasi. Pengguna yang dapat membuka server lokal yang sama dapat melihat dan mengelola koleksi yang sama. Jangan masukkan token atau kata sandi ke dokumen atau deskripsi.

Jika tombol pengelolaan menampilkan petunjuk server, jalankan `python3 serve.py` dan buka [Atlas lokal](http://127.0.0.1:4141/#atlas). Fitur ini memerlukan backend Python. [Mode statis](architecture.md#hosting-dan-deployment-vercel) hanya menampilkan antarmuka.

## Apa itu RAG?

Dalam retrieval-augmented generation (RAG), sistem memilih potongan informasi yang relevan dari koleksi kemudian memberi model konteks untuk menyusun jawaban. Tanpa model, pencarian dokumen lokal tetap dapat menampilkan petikan dan rujukan.
