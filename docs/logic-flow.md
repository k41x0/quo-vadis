# Alur kerja Quo Vadis

## Logic flow dan alur kerja Quo Vadis

1. Pengguna memilih objek kantor, tombol di dock, atau pintasan keyboard.
2. Browser mengarahkan pilihan ruangan ke `switchRoom` dan pilihan panel ke `openPanel`. Pilihan dari Main Agent memakai panel yang sama.
3. Perintah lokal dijalankan di browser. Pertanyaan dikirim ke server Python bersama ID koleksi aktif.
4. Server menjalankan mode Atlas, Model AI atau Agents yang dipilih pengguna. Main Agent menampilkan hasil dan sumber dalam percakapan mode yang dipilih.

## Navigasi kantor, buku Atlas dan Tools

[app.js](../public/app.js) membentuk dock dan memasang pintasan. Saat pengguna memilih rak, monitor atau karakter tengah, [rooms.js](../public/rooms.js) memperbesar area tujuan lalu menampilkan Atlas, Tools atau Main Agent. Ruang Tools hanya menampilkan UNDER CONSTRUCTION dan tidak memuat peluncur tool. Tombol **Tanya Atlas Compass** menutup buku dan berpindah ke ruang Main Agent. Tekan Esc untuk menutup panel, lalu Esc lagi untuk kembali ke kantor.

## Alur perpindahan ruang dan riwayat browser

Fungsi `switchRoom` menutup dialog, mengaktifkan satu ruang, menonaktifkan interaksi di ruang lain dan memperbarui judul. Navigasi lewat tombol menambahkan fragmen ruang ke riwayat browser. Saat halaman dibuka atau fragmen berubah, `restoreRoom` membaca alamat dan memilih ruang tanpa menambah riwayat. Alamat kosong atau tidak dikenal membuka Kantor.

## Alur kerja Main Agent

Fungsi `run` di [app.js](../public/app.js) memeriksa perintah seperti `panduan` dan `catatan` terlebih dahulu. Perintah yang cocok langsung membuka panel atau berpindah ruang. Teks lain menjadi pertanyaan untuk sumber aktif; Atlas Compass adalah RAG bawaan. Jika pengguna memilih Model AI, prompt dikirim ke akun/model terpilih dengan memory dan riwayat terpilih sesuai [izin workspace](memory.md), tanpa RAG atau tool; lihat [integrasi model AI](ai-models.md). Jika pengguna memilih Agents, runtime menjalankan seleksi Direct, Manual atau Automatic hanya pada profil yang dipilih, dengan retrieval RAG opsional dan batas per langkah. [Agent workspace](agents.md) menjelaskan sequential, parallel dan trace. Respons ditampilkan sebagai teks dan tidak dijalankan sebagai perintah. Area percakapan dibuat sekali sehingga pengguna bisa pindah ruang saat menunggu jawaban.

## Alur kerja dan pertanyaan Atlas Compass

1. Main Agent mengirim satu pertanyaan dan ID Atlas Compass (serta satu pertanyaan sebelumnya bila tersedia di sesi koleksi yang sama) melalui `POST /api/rags/ask`. Server memeriksa alamat host, asal permintaan, tipe data dan panjang pertanyaan.
2. [Mesin pencarian](../atlas/retrieval.py) membaca sumber dari [manifest Compass](../atlas/atlas-compass/manifest.json). Ia mencocokkan konsep lalu mencari hingga tiga petikan berdasarkan judul dan isi.
3. Tanpa bukti yang cukup, proses berhenti. Jika model lokal diaktifkan, model menerima pertanyaan dan bagian terpilih. Tanpa model, pengguna mendapat petikan panduan.
4. Server mengembalikan jawaban, mode, rujukan dan metrik seleksi bukti; statistik token hanya tersedia jika model melaporkannya. Klien juga dapat menggunakan endpoint `/api/rags/retrieve` untuk memperoleh bukti tanpa jawaban generatif. Buka rujukan untuk melihat berkas, bagian, rentang baris dan teks sumber.

## Alur kerja memory dan chat

Memory Manager membentuk chat reguler pada prompt pertama atau pengguna memilih chat/temporary dari panel. Server memilih konteks dari workspace, scope dan actor terpilih; model gateway dan agent menerima konteks terbatas. RAG langsung hanya menerima pertanyaan dan query sebelumnya dari koleksi lokal sama. Riwayat reguler disimpan sebagai turn; temporary di RAM, tidak ada write ke registry chat. Lihat [panduan memory](memory.md).

## Alur kerja monitoring dan catatan

Kucing dan perintah monitoring membuka fungsi `showMonitor` yang sama. Server mencatat hasil operasi yang diaktifkan pengguna melalui hook AI, RAG, agent, task dan memory; sampler lokal bersifat opsional. Panel mengambil dashboard dari `GET /api/monitoring` dan indikator kucing mengikuti alert belum diakui. Catatan tetap disimpan di browser saat pengguna mengetik. Data monitoring dan catatan tidak masuk indeks Atlas Compass. Lihat [Workspace Monitoring](monitoring.md).

## Alur integrasi RAG dan tool pengguna

Untuk [RAG sendiri](atlas-rag.md), buka **Atlas → + Tambah RAG**. Unggah [paket ZIP](format-rag.md), gunakan impor cepat, atau pilih connector [REST, MCP atau custom adapter](external-rag.md) dan alamat layanan tepercaya. Untuk External RAG, server hanya mengirim satu query ke endpoint terdaftar, menormalisasi jawaban atau bukti, dan menggunakan model lokal hanya bila diperlukan oleh retrieval. Pilih koleksi di Main Agent sebelum mengirim pertanyaan. Server hanya memproses sumber pada koleksi itu. [Integrasi tool CLI](tools.md) masih rencana; tidak ada registrasi, pemasangan, atau eksekusi CLI dalam versi ini.
