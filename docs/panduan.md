# Panduan penggunaan Quo Vadis

## Apa itu Quo Vadis?

Quo Vadis adalah workspace AI untuk pengguna umum. Versi saat ini berupa ruang kerja web lokal dengan kantor pixel art. Klik objek atau gunakan dock untuk membuka Main Agent, perpustakaan Atlas, ruang Tools (UNDER CONSTRUCTION), catatan dan aktivitas. Kucing membuka monitoring domain. Atlas Compass menjawab pertanyaan dari dokumentasi penggunaan.

## Daftar panduan

| Tujuan | Mulai dari |
| --- | --- |
| Membuka kantor dan mengenali menu | [Mulai di komputer sendiri](#mulai-di-komputer-sendiri) |
| Membaca panduan dan menjalankan perintah | [Atlas dan Main Agent](#atlas-dan-main-agent) |
| Memeriksa status Tools dan mencatat kondisi domain | [Tools dan monitoring](#tools-dan-monitoring) |
| Menghubungkan koleksi dan layanan RAG milikmu | [Tutorial integrasi Atlas](atlas-rag.md) |
| Menyusun paket RAG dan mengecek kolom wajib | [Format paket Atlas](format-rag.md) |
| Memahami status integrasi tool | [Status Tools](tools.md) |

## Mulai di komputer sendiri

### Menjalankan Quo Vadis di server lokal

1. Buka terminal di folder `quo-vadis`. Gunakan Python 3.9 atau lebih baru.
2. Jika server belum berjalan, jalankan `python3 serve.py`. Biarkan terminal terbuka.
3. Buka [kantor lokal](http://127.0.0.1:4141). Gunakan alamat yang sama setiap kali agar catatan dan pengaturan tetap terlihat.
4. Untuk menghentikan server yang dijalankan dari terminal, tekan Ctrl+C. Jika kamu memakai layanan sementara, lihat [cara menghentikannya](../README.md#jalankan-di-komputer-sendiri).

Kamu juga bisa membuka [public/index.html](../public/index.html) langsung untuk menggunakan panel lokal dan membaca buku. Untuk bertanya ke Atlas Compass, gunakan server Python.

### Cara berpindah ruang di Quo Vadis

Quo Vadis memiliki empat ruang. Kantor (`#kantor`) adalah tampilan awal. Atlas (`#atlas`) memuat perpustakaan, Tools (`#tools`) menampilkan UNDER CONSTRUCTION dan Main Agent (`#main-agent`) menyediakan tempat untuk menulis prompt. Gunakan dock, menu ruang di atas atau avatar. Di dalam ruang, pilih **Kantor** untuk pulang.

Setiap ruang punya alamat sendiri. Misalnya, buka [ruang Main Agent](http://127.0.0.1:4141/#main-agent) langsung. Tombol kembali dan maju di browser mengikuti riwayat ruang. Panel seperti Catatan dapat ditutup di ruang yang sama.

### Navigasi kantor dan pintasan keyboard

| Tekan | Atau klik | Hasil |
| --- | --- | --- |
| `1` | Karakter tengah | Masuk ke ruang Main Agent untuk bertanya atau memberi perintah. |
| `2` | Karakter kiri atau rak buku | Perpustakaan Atlas terbuka. |
| `3` | Karakter kanan atau monitor | Desktop K41 OS menampilkan aplikasi. |
| `4` | Catatan | Tulis catatan dan unduh salinan teks. |
| `5` | Aktivitas | Lihat hingga 50 aktivitas terakhir. |
| `M` | Kucing | Kelola daftar domain. |

Geser kantor di layar kecil. Tekan `Esc` sekali untuk menutup panel, lalu sekali lagi untuk kembali dari ruangan ke kantor. Tekan `?` untuk semua pintasan. Di Pengaturan, **Kurangi animasi** melewati transisi kamera.

## Atlas dan Main Agent

**Atlas → buku Atlas** membuka pengantar Atlas Compass. Klik **Tanya Atlas Compass** atau buka Main Agent langsung. Tanyakan “Bagaimana arsitektur Quo Vadis?”, “Jelaskan logic flow”, “Bagaimana cara integrasi RAG sendiri?” atau “Bagaimana menambahkan tool?”. Klik rujukan untuk membaca sumber jawaban.

### Cara membuka ruang Main Agent dan menulis prompt

Klik karakter tengah, pilih **Main Agent** di dock atau tekan `1` dari kantor. Ketik hingga 500 karakter. Tekan Enter atau tombol panah untuk mengirim. Gunakan Shift + Enter untuk membuat baris baru. Pilih tombol topik untuk mengirim pertanyaan contoh. Klik rujukan di jawaban untuk melihat sumbernya.

Saat kamu pindah ruang, teks yang belum dikirim dan 30 pesan terakhir tetap ada selama tab tidak dimuat ulang. Pertanyaan yang sedang diproses tetap bisa selesai. Isi prompt tidak masuk ke alamat halaman. Saat mengetik, pintasan navigasi seperti angka dan huruf M dinonaktifkan.

### Perintah lokal Main Agent

Ketik `atlas`, `tools` atau `kantor` untuk berpindah ruang. Ketik `koleksi` untuk memilih RAG. Ketik `panduan` untuk membuka buku, `monitoring` untuk daftar domain, atau `catatan`, `aktivitas` dan `pengaturan` untuk panel terkait. Pertanyaan lain masuk ke koleksi terpilih. Setiap pertanyaan diproses sendiri. Koleksi terdaftar tidak bisa diedit; pengguna dapat menambah atau menghapus koleksi pribadi melalui Atlas. Pilih Atlas-managed RAG untuk impor sumber atau External RAG untuk menghubungkan layanan independen melalui [REST native, MCP atau custom adapter](external-rag.md), lokal atau HTTPS remote yang diizinkan. Lihat [kategori dan kemampuan](atlas-rag.md#kategori-rag-atlas-managed-rag-dan-external-rag).

## Tools dan monitoring

### Fitur Tools

Klik **Tools** untuk melihat UNDER CONSTRUCTION. Integrasi CLI belum tersedia. Monitoring melalui kucing, serta Catatan dan Aktivitas melalui pintasan/panel terpisah, tetap berfungsi. Lihat [status Tools](tools.md).

### Membuka catatan dan mengunduh teks

Tekan `4` di kantor atau gunakan perintah catatan. Ketik catatan untuk menyimpannya otomatis di browser. Pilih **Unduh .txt** untuk menyimpan salinan ke komputer. Buka **Aktivitas** untuk melihat riwayat lokal.

### Menambahkan domain ke monitoring

Klik **kucing** atau ketik monitoring di Main Agent. Masukkan `example.org`, klik **Tambah**, lalu pilih status yang kamu amati. Status awal adalah **Belum dicek**. **Peringatan** atau **Offline** memunculkan tanda seru pada kucing. Status ini diisi manual. URL dengan jalur seperti `example.org/blog/` disimpan sebagai nama host saja.

### Kucing dan status domain

Klik kucing untuk membuka Monitoring. Tanda seru muncul bila ada domain berstatus Peringatan atau Offline. Pengguna mengisi status secara manual. Belum ada pemeriksaan otomatis atau koneksi ke situs yang dicatat.

## Penyimpanan data dan privasi catatan

Catatan, riwayat, preferensi dan status domain tersimpan di browser pada alamat yang dipakai. Chat reguler tersimpan di server lokal dan dapat dibuka kembali melalui [Memory](memory.md); temporary chat berada di RAM dan tidak ikut riwayat. Catatan lokal tetap berada di browser. Unduh catatan penting sebelum membersihkan data browser. Atlas Compass tidak bisa membaca isi catatan atau status domain pribadi. Dokumen yang kamu impor tersimpan di server lokal. Lihat [penyimpanan koleksi](atlas-rag.md#penyimpanan-dan-akses).

### Pemecahan masalah

| Gejala | Langkah berikutnya |
| --- | --- |
| Port 4141 sudah dipakai | Coba buka [alamat lokal](http://127.0.0.1:4141) sebelum menjalankan server kedua. |
| Catatan menghilang setelah berpindah alamat | Kembali ke alamat semula. `localhost`, `127.0.0.1` dan file lokal memiliki ruang penyimpanan berbeda. |
| Atlas Compass tidak tersedia | Buka alamat lokal melalui `python3 serve.py`. Periksa [dokumen sumber dan layanan model](../atlas/atlas-compass/README.md). |
| Ingin menambah RAG sendiri | Klik **Atlas → + Tambah RAG**. Ikuti [panduan impor atau connector External RAG](atlas-rag.md). |
| Ingin memasang tool | Belum tersedia; lihat [status Tools](tools.md). |

## Sebelum mengikuti tutorial pengembang

Gunakan salinan kerja terpisah untuk pengembangan Quo Vadis. Untuk menjalankan salinan berdampingan dengan aplikasi utama, jalankan perintah berikut dari direktori salinan.

```sh
python3 -B -c 'from serve import LocalUI, ThreadingHTTPServer; ThreadingHTTPServer(("127.0.0.1", 4142), LocalUI).serve_forever()'
```

Buka [salinan uji](http://127.0.0.1:4142). Mulai ulang proses salinan setelah mengubah Python. Muat ulang tab setelah mengubah JavaScript atau HTML. Jalankan `python3 -B -m unittest -v` untuk memeriksa fungsi bawaan. Uji perubahan sesuai kontrak yang tersedia.

Untuk melepas contoh, hentikan proses salinan dan kembali ke direktori serta alamat aplikasi semula. Jika kamu memindahkan perubahan ke proyek utama, hapus juga pemetaan perintah, ikon atau profil, dan rute server terkait ketika melepas integrasi.
