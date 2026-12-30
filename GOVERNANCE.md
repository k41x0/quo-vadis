# Governance Quo Vadis

## Arah produk

Kesepakatan dan arah diskusi per 30 Desember 2026 berikut menjadi acuan perancangan. Lihat [README](README.md) untuk tahap implementasi.

| ID | Status | Cakupan |
| --- | --- | --- |
| QV-001 | Target produk | Quo Vadis menyediakan WebUI yang bisa diakses melalui domain. k41-core menjadi rujukan identitas, konteks dan keputusan tiap proyek. |
| QV-002 | Arah pilihan | Mode hybrid memungkinkan pengguna bekerja langsung melalui panel atau mendelegasikan tugas kepada Main Agent. |
| QV-003 | Referensi terpilih | Gaya WebUI mengikuti K41 Nexus Prototype. Keputusan tentang kode, aset, runtime dan teknologi ditinjau terpisah. |
| QV-004 | Digantikan oleh QV-006 | Integrasi khusus proyek yang semula ditargetkan telah dilepas dari versi bawaan. |
| QV-005 | Keputusan urutan dan hosting | Versi pertama berjalan lokal. Vercel dengan subdomain menjadi tujuan deployment berikutnya. |
| QV-006 | Keputusan 30 Desember 2026 | Workspace bawaan berfokus pada penggunaan Quo Vadis. Satu-satunya RAG yang direncanakan sebagai bawaan berisi dokumentasi penggunaan Quo Vadis. Koleksi dan tool khusus pengguna tetap opsional. |
| QV-007 | Implementasi QV-006, 30 Desember 2026 | Atlas Compass (`atlas-compass`) adalah satu-satunya RAG bawaan. Pengetahuannya berasal dari dokumen terdaftar dalam `docs/` yang membahas arsitektur, alur kerja, penggunaan dan integrasi RAG serta tool pengguna. |
| QV-008 | Implementasi 30 Desember 2026 | Empat ruang memiliki alamat masing-masing agar dapat dikunjungi langsung. Kantor tetap menjadi tampilan awal. Atlas berisi buku, Tools berisi desktop, dan Main Agent menjadi ruang untuk menulis prompt. |
| QV-009 | Implementasi 30 Desember 2026 | Pengguna dapat menambah, mengubah, memilih dan menghapus RAG dari Atlas tanpa mengubah kode. Atlas Compass tetap menjadi satu-satunya koleksi bawaan. Dokumen impor dan layanan RAG lokal dipilih per koleksi agar sumber dan percakapan tidak bercampur. |
| QV-010 | Implementasi 30 Desember 2026 | Memperjelas QV-007 dan QV-009. Pisahkan kode dan profil di `atlas/` serta aplikasi di `tools/`. Compass membaca profilnya di `atlas/atlas-compass/` beserta panduan umum terdaftar di `docs/`. [Paket Atlas v1](docs/format-rag.md) menetapkan sumber, konsep, kepemilikan dan revisi agar koleksi bisa diperiksa sebelum dipakai. Impor cepat membentuk metadata ini otomatis. Layanan lokal memakai kontrak HTTP terpisah. |

## Batas kewenangan

| Pemilik | Yang menjadi rujukan | Tanggung jawab Quo Vadis |
| --- | --- | --- |
| k41-core | Identitas, konteks proyek dan keputusan yang telah disepakati | Memilih konteks yang relevan dan membatasi akses sesuai pengguna serta proyek aktif. |
| Pengelola integrasi opsional | Kontrak aplikasi, izin dan sumber rujukan masing-masing | Pertahankan pemisahan antara data pengguna dan panduan bawaan. |
| [K41 Nexus Prototype](https://github.com/k41x0/k41-nexus-prototype) | Perilaku Pixel Agents yang diamati dan referensi visual | Menentukan pengalaman pengguna Quo Vadis sendiri berdasarkan referensi tersebut. |
| Quo Vadis | Workspace, interaksi manual dan agent, navigasi serta integrasi | Menjaga kedua jalur tetap konsisten dan menjelaskan bila sebuah kemampuan tidak tersedia. |

## Pengelolaan perubahan

- Catat keputusan produk di sini dengan tanggal, alasan dan keputusan lama yang terpengaruh. Simpan alternatif teknis di [arsitektur](docs/architecture.md).
- Saat kontrak eksternal berubah, perbarui [pemetaan integrasi](docs/integrations.md) sesuai versi yang didukung. Perubahan kebijakan penyedia atau sumber pengetahuan dilakukan pada repo pemiliknya.
- Bedakan usulan, implementasi dan verifikasi. Klaim integrasi berfungsi perlu menyebutkan versi yang diuji, skenario, hasil dan batas pengujian.
- Akses melalui domain tidak memberikan izin untuk menerbitkan isi repositori privat. Hindari memasukkan corpus, kredensial, atau konfigurasi internal ke aset frontend dan contoh publik.
