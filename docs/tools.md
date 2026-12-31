# Integrasi tool

[← Panduan penggunaan](panduan.md)

## Integrasi tool

**UNDER CONSTRUCTION.** Ruang Tools belum dapat digunakan untuk menambahkan, memasang, atau menjalankan program. Buka menu Tools atau alamat `#tools` untuk melihat status; peluncur desktop dinonaktifkan. Panel Monitoring lewat kucing, Catatan dan Aktivitas tetap independen melalui pintasan atau perintah masing-masing. Tidak ada CLI runtime, tool registry, import repository, pemasangan dependency, atau endpoint eksekusi yang tersedia pada versi ini.

## Target Tool Integration

Tools ditujukan sebagai wadah pengelolaan program CLI independen milik pengguna, bukan RAG, model AI, agent, atau daftar aplikasi yang ditentukan Quo Vadis. Pengguna menentukan utilitas yang digunakan sesuai kebutuhan kerja dan akses sahnya, tanpa mengubah source code Quo Vadis. Tool tetap dapat berfungsi tanpa model, RAG atau Sub-Agent.

Target adapter awal adalah Python dan Go untuk CLI. Arsitektur dapat diperluas ke runtime lain; GUI/WebUI mandiri dan bahasa lain bukan scope awal. Target integrasi berasal dari tool lokal atau repository GitHub yang dipilih pengguna dengan versi teridentifikasi. Belum ada jaminan setiap CLI atau repository kompatibel; bentuk manifest, dependency/build, executable, parameter, proses dan output perlu dirancang dan diuji sebelum implementasi.

## Batas runtime yang direncanakan

Wadah direncanakan mengelola registrasi, konfigurasi, validasi kompatibilitas, lifecycle proses, output/error dan pemisahan environment per tool. Kode dan dependency harus ditinjau sebelum instalasi atau eksekusi; tidak ada eksekusi otomatis kode repository tak tepercaya, shell bebas, akses jaringan/filesystem tanpa izin atau tindakan terhadap sistem pihak lain tanpa otorisasi. Fungsi internal tool merupakan tanggung jawab pengembangnya; Quo Vadis tetap bertanggung jawab atas batas eksekusi, izin dan isolasi. Integrasi dengan Agent bersifat opsional dan belum ditetapkan kontraknya.

Pekerjaan implementasi, pengujian kompatibilitas, sandboxing dan verifikasi izin ditunda. Jangan menganggap tampilan UNDER CONSTRUCTION sebagai runtime atau fitur yang telah berfungsi.
