# Arsitektur Quo Vadis

## Arsitektur Quo Vadis

Antarmuka HTML, CSS dan JavaScript menangani navigasi, panel dan pengelolaan koleksi. Server Python `serve.py` menyajikan aset dan menerima permintaan. [Katalog Atlas](../atlas/__init__.py) memilih koleksi. [Validator](../atlas/package.py) memeriksa paket. [Mesin pencarian](../atlas/retrieval.py) mencari bukti dalam panduan atau dokumen impor. External RAG dapat menyediakan bukti atau jawaban dari koleksinya sendiri melalui lapisan connector. [Model Gateway](ai-models.md) terpisah dari Atlas: registry akun dan model discovery untuk inferensi teks satu prompt; login resmi bersifat opsional. [Agent workspace](agents.md) mengomposisikan gateway dan Atlas melalui registry profil pengguna serta runtime selective routing lokal. Mode model dan RAG langsung dipertahankan.

## Stack teknologi lokal

Antarmuka memakai HTML, CSS, JavaScript dan Canvas untuk ikon. Backend memakai Python 3.9 atau lebih baru dengan pustaka standar untuk operasi lokal; login ChatGPT memerlukan dependensi opsional verifikasi JWT kriptografis. Indeks pencarian berada di memori. SQLite menyimpan koleksi tambahan di `.quo-vadis/atlas.sqlite3`.

## Frontend dan penyimpanan browser

[Antarmuka](../public/index.html) berjalan tanpa proses build. [app.js](../public/app.js) mengelola dock, dialog, Main Agent dan pintasan. [rooms.js](../public/rooms.js) mengatur kamera dan navigasi empat ruang lewat fragmen URL. [Atlas](../atlas/ui.js) mengelola buku, formulir dan koleksi. [Panel lokal](../tools/desktop.js) mengelola monitoring, catatan dan aktivitas; ruang Tools hanya menampilkan UNDER CONSTRUCTION. Ruang Main Agent menampung formulir prompt dan percakapan. Buku, Monitoring, Catatan dan Aktivitas menggunakan dialog di atas ruang aktif. Browser menyimpan preferensi, catatan dan aktivitas di localStorage. [Monitoring](monitoring.md) memakai modul Python terpisah, hook operasi aktual dan SQLite lokal privat yang tidak masuk Atlas. Sampling resource opsional dijadwalkan oleh server. Chat reguler pada server lokal tersimpan di registry memory; temporary chat memakai RAM server dan tidak masuk riwayat reguler.

## Backend Python dan API Atlas Compass

[Server lokal](../serve.py) mendengarkan di 127.0.0.1 pada port 4141. GET menyajikan aset publik dan daftar koleksi via `/api/rags`. Profil membedakan Atlas-managed RAG (Compass, paket, dokumen) dari External RAG (layanan independen) dengan kategori dari jenis koleksi dan capability hulu dari profil connector atau jenis koleksi lama. [Lapisan connector](../atlas/external.py) menormalisasi REST native, MCP Streamable HTTP dan custom adapter JSON. HTTP loopback serta HTTPS remote dengan IP publik dipin dan izin operator tersedia. Format pengetahuan internal tidak ditentukan Atlas. Registrasi connector disimpan terpisah dari koleksi, tanpa menyimpan token. POST ke `/api/rags/ask` menerima JSON dengan `id` koleksi dan `query` sepanjang 1–500 karakter. Hasil berisi `answer`, `mode`, `sources` dan metrik pada jalur lokal. `POST /api/rags/retrieve` memakai pipeline bukti sama tanpa memanggil model; lihat [kontrak retrieval](atlas-rag.md#api-retrieval-atlas). Nomor baris sumber dimulai dari 1. Jalur `/api/atlas-compass` tetap menerima pertanyaan klien lama. Lihat [alur permintaan](logic-flow.md#alur-kerja-dan-pertanyaan-atlas-compass).

## Runtime Agent lokal

[Registry agent](../agents/__init__.py) menyimpan profil yang dibuat pengguna secara terpisah; router memilih Main Agent atau Sub-Agent yang relevan dari kandidat yang diizinkan. Role agent, pemilihan akun/model dan RAG tidak di-hardcode. Orchestrator preflight binding dan menjalankan langkah terpilih melalui gateway dan retrieval Atlas. Sequential meneruskan hasil segera sebelumnya; parallel menjalankan independen. Tidak ada broadcast, inferensi routing tambahan atau tool execution. Status dan penggunaan token yang diketahui dikembalikan per langkah; lihat [batas runtime](agents.md).

## Memory dan Context Manager

[Registry memory](../memory/__init__.py) memisahkan chat, workspace dan entri memory dari kredensial dan koleksi Atlas. Context Manager memilih data terotorisasi dalam anggaran karakter sebelum gateway atau agent terpilih; tidak menginjeksi saved memory ke connector RAG. Memory bukan knowledge base atau sumber governance. Temporary chat hanya di RAM. Lihat [kontrak memory](memory.md).

## Hosting dan deployment Vercel

Konfigurasi [Vercel](../vercel.json) menyalin `atlas/ui.js` dan `tools/desktop.js` ke `public/` saat build. Hanya folder itu yang disajikan. Atlas Compass memerlukan server Python dengan akses ke dokumen terdaftar. Untuk menjalankannya di domain, siapkan backend, autentikasi dan izin terpisah. Deployment dan pemilihan subdomain masih direncanakan. Server/online, Docker dan Podman merupakan target tambahan; aplikasi Android khusus juga ditargetkan. Belum ada verifikasi implementasi target tersebut.

## Target arsitektur

Arah produk dikelola secara terpusat oleh pemilik proyek. Diagram ini menunjukkan pembagian pekerjaan logis yang diusulkan. Setiap kotak belum tentu memerlukan proses tersendiri.

```text
                Domain dan sesi pengguna
                           │
                 WebUI kantor pixel art
                     ┌─────┴─────┐
                Panel manual    Chat
                     │           │
                     │       Main Agent
                     └─────┬─────┘
                           ▼
              Izin dan operasi workspace
                ┌──────────┼──────────┐
                ▼          ▼          ▼
           Konteks     Panduan     Alat
           proyek      Quo Vadis   opsional
```

## Usulan jalur eksekusi untuk banyak pengguna

Panel manual memanggil operasi workspace secara langsung. Main Agent menerjemahkan maksud pengguna ke operasi yang sama. Setiap operasi memeriksa identitas, proyek aktif, izin dan target sebelum mengakses data atau menjalankan tindakan.

Untuk integrasi opsional yang menjalankan pekerjaan panjang, simpan hubungan antara pengguna, proyek dan ID pekerjaan dari alat. Setelah koneksi pulih, periksa status dengan ID tersebut sebelum menawarkan percobaan ulang.

## Kandidat untuk pengembangan berikutnya

| Area | Kandidat | Pertanyaan yang perlu dijawab |
| --- | --- | --- |
| WebUI | React, TypeScript, Vite, Tailwind CSS dan Canvas 2D | Seberapa banyak pola Nexus bisa dipakai dengan lancar pada perangkat target? |
| Backend workspace | Go, TypeScript pada Node.js, Rust atau C | Bagaimana penggunaan memori, latensi, kemudahan pemeliharaan dan dukungan pustaka pada beban yang sama? |
| Komunikasi | REST untuk operasi, WebSocket atau SSE untuk pembaruan | Apakah klien memerlukan komunikasi dua arah terus-menerus? Bagaimana memulihkan progres setelah koneksi putus? |
| Penyimpanan workspace | SQLite atau PostgreSQL | Berapa jumlah pengguna, penulis bersamaan dan instans yang harus didukung? |
| Retrieval | Atlas Compass untuk dokumentasi penggunaan Quo Vadis | Bagaimana memilih revisi panduan dan memeriksa rujukan untuk setiap jawaban? |
| Deployment | Proses native atau container di balik reverse proxy | Siapa yang dapat masuk, di mana data privat disimpan, dan bagaimana pembaruan serta pemulihannya? |

## Keputusan berikutnya

1. Tetapkan perangkat target, model akses pengguna dan volume pekerjaan normal serta puncak.
2. Tentukan batas data yang dibutuhkan integrasi pilihan pengguna dan cara melepasnya tanpa mengganggu fungsi bawaan.
3. Tentukan lokasi eksekusi Atlas Compass di domain dan materi yang boleh diteruskan ke model. Uji kualitas jawaban dan ketepatan sumber secara terpisah dari kecepatan pencarian.
4. Bandingkan kandidat stack dengan [skenario integrasi](integrations.md) yang sama sebelum menetapkan bahasa, penyimpanan atau topologi layanan.

Usulan engine C di Nexus hanya berlaku untuk arah desain engine tersebut.
