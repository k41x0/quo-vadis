# Quo Vadis

**[Panduan penggunaan Quo Vadis](docs/panduan.md)** · [Hubungkan RAG ke Atlas](docs/atlas-rag.md) · [Status Tools](docs/tools.md)

Quo Vadis adalah workspace AI independen untuk pengguna umum, dibangun di atas fondasi ekosistem k41. Versi saat ini berjalan lokal. Pilih karakter atau objek di kantor pixel art, gunakan dock, atau tekan tombol angka 1–5. Di layar kecil, geser kantor untuk melihat meja lain. Tekan `?` untuk melihat pintasan.

Buka **Atlas → buku Atlas → Tanya Atlas Compass** untuk bertanya tentang Quo Vadis. **Tools** menampilkan UNDER CONSTRUCTION; belum dapat digunakan. Monitoring tetap dibuka lewat kucing. Tekan `Esc` untuk menutup panel atau kembali ke kantor. Pengaturan **Kurangi animasi** melewati transisi kamera.

## Empat ruang

| Ruang | Fungsi |
| --- | --- |
| [Kantor](http://127.0.0.1:4141/#kantor) | Tampilan awal. Klik karakter, rak buku atau monitor untuk masuk ke ruang lain. Kucing membuka Monitoring. |
| [Atlas](http://127.0.0.1:4141/#atlas) | Baca profil, impor paket dan kelola koleksi. |
| [Tools](http://127.0.0.1:4141/#tools) | UNDER CONSTRUCTION; integrasi CLI belum tersedia. |
| [Main Agent](http://127.0.0.1:4141/#main-agent) | Tulis prompt untuk koleksi aktif atau jalankan perintah lokal. |

Pilih ruang lewat dock atau menu di bagian atas. Di ponsel, menu juga tersedia melalui avatar. Gunakan tombol kembali dan maju di browser untuk menelusuri ruang yang dikunjungi. Draf dan pesan bertahan selama berpindah ruang di tab yang sama. Chat reguler dapat dibuka kembali melalui Memory setelah muat ulang halaman.

## Jalankan di komputer sendiri

Gunakan Python 3.9 atau lebih baru dari direktori `quo-vadis`. Tidak perlu menginstal paket tambahan.

```sh
python3 serve.py
```

Buka [127.0.0.1:4141](http://127.0.0.1:4141). Server hanya mendengarkan koneksi lokal. Hentikan dengan Ctrl+C. Bila server sudah dijalankan sebagai unit sementara `quo-vadis-local`, cukup buka alamat tadi. Untuk menghentikan unit tersebut gunakan `systemctl --user stop quo-vadis-local.service`.

Tanpa Python, buka [public/index.html](public/index.html) langsung di browser. Penyimpanan saat membuka file langsung bergantung pada browser. Tanya jawab Atlas Compass memerlukan server lokal. Semua fitur bawaan bekerja tanpa checkout repo lain.

## Atlas Compass

Buka **Main Agent** dan tanyakan “Bagaimana cara integrasi RAG sendiri?” atau pilih salah satu dari empat topik. Buka rujukan untuk melihat sumber beserta nomor barisnya. Perintah lokal seperti `catatan` tetap membuka panel secara langsung.

[Atlas Compass](atlas/atlas-compass/README.md) memakai dua belas sumber dokumentasi (sebelas panduan dan satu profil Compass) yang terdaftar di [manifest](atlas/atlas-compass/manifest.json). Kode dan konfigurasi ada di [atlas/](atlas/). Panel lokal Monitoring, Catatan dan Aktivitas berada di [tools/](tools/), terpisah dari ruang Tools yang ditunda. Folder [docs/](docs/) berisi panduan untuk pengguna dan pengembang. Secara bawaan, jawaban berupa petikan yang dipilih berdasarkan pertanyaan. Untuk menghasilkan jawaban dengan model bahasa, [hubungkan layanan model lokal](atlas/atlas-compass/README.md#cara-mengaktifkan-model-lokal). Tidak ada model yang dibundel. Klien lokal dapat menggunakan [API retrieval tanpa model](docs/atlas-rag.md#api-retrieval-atlas); pertanyaan langsung tetap tersedia.

## Integrasi model AI

Buka **Main Agent → Model AI** untuk menambah akun/provider, menyambungkan login ChatGPT resmi (dependensi opsional), memilih model dari katalog provider dan berpindah akun/model. Native API, Standard API dan Custom JSON adapter didukung sesuai kontrak. Model AI sekarang mendukung inferensi teks secara terpisah dari RAG; mode langsung tidak menjalankan agent/sub-agent atau tool. Lihat [Integrasi model AI](docs/ai-models.md) untuk konektivitas, OAuth, batas keamanan dan pengujian.

## Tambahkan RAG sendiri

Buka [Atlas](http://127.0.0.1:4141/#atlas) dan klik **+ Tambah RAG**. Pilih **Atlas-managed RAG** untuk mengimpor [Paket Atlas ZIP terstruktur](docs/format-rag.md) atau **Impor cepat** untuk Markdown/teks. Pilih **External RAG** untuk menghubungkan layanan independen melalui [REST native, MCP atau custom adapter](docs/external-rag.md). HTTP lokal serta HTTPS remote yang diizinkan operator didukung; kontrak HTTP lokal lama tetap tersedia. Simpan lalu klik **Tanya**. Pilih sumber di kanan atas Main Agent untuk berpindah koleksi. Koleksi terdaftar hanya-baca; pengguna dapat menambah atau menghapus koleksi pribadi, bukan mengeditnya. Lihat [format dan aturan impor](docs/atlas-rag.md).

Koleksi tambahan tersimpan di `.quo-vadis/atlas.sqlite3` dan dibagikan ke semua tab yang mengakses server yang sama. Gunakan server ini hanya untuk pemakaian lokal pribadi.

## Fitur versi lokal

| Panel | Yang bisa dicoba |
| --- | --- |
| Main Agent | Buka `panduan`, `monitoring`, `catatan`, `aktivitas` atau `pengaturan` melalui perintah lokal. |
| Atlas | Buka buku Atlas untuk mengenal Atlas Compass dan masuk ke Main Agent. |
| Workspace Monitoring | Klik kucing atau tekan `M`. Aktifkan kategori/target, lihat operasi, usage, resource lokal dan alert. Lihat [panduan Monitoring](docs/monitoring.md). Tidak ada probe domain atau inferensi tambahan. |
| Catatan | Tulis catatan yang tersimpan otomatis dan unduh sebagai berkas teks. |
| Aktivitas | Lihat atau hapus riwayat 50 operasi terakhir. |

Catatan, aktivitas dan preferensi tersimpan di penyimpanan browser. Monitoring opt-in memiliki penyimpanan lokal privat terpisah; chat reguler tersimpan di registry memory dan temporary chat di RAM. Belum ada akun atau sinkronisasi lintas perangkat.

## Agent workspace

Buka **Main Agent → Agents** untuk konfigurasi Main Agent, membuat Sub-Agent opsional dan memilih Direct, Manual atau Automatic. Routing lokal hanya memanggil agent terpilih; manual mendukung sequential dan parallel. RAG retrieval opsional per profil; tidak ada model atau agent tambahan wajib. [Kontrak dan panduan agent](docs/agents.md) menjelaskan izin, batas konteks, ambang token dan pengujian. Eksekusi tool dan deployment multi-user belum tersedia.

## Memory dan chat history

Buka **Main Agent → Memory** untuk chat reguler atau temporary, pengaturan workspace, custom instructions, saved memory dan reference history. Konteks terpilih mengikuti akun/model yang dipilih dan izin agent; RAG langsung tidak menerima personalization. Lihat [Memory dan context management](docs/memory.md) untuk pengelolaan scope, proposal, anggaran, privasi dan kontrak API.

## Pengujian dan rencana hosting

Jalankan `python3 -B -m unittest -v` untuk menguji aset publik, panduan bawaan dan batas akses server. Contoh modul di folder `docs/` bisa dibaca sebagai dokumentasi. Kode contoh tidak dijalankan otomatis.

[Konfigurasi Vercel](vercel.json) menyalin `atlas/ui.js` dan `tools/desktop.js` ke [public/](public/) dan memilih folder ini sebagai [direktori output statis](https://vercel.com/docs/builds/configure-a-build). Belum ada deployment atau pengaturan subdomain. `serve.py` khusus penggunaan lokal. Integrasi privat di domain memerlukan backend dengan autentikasi dan otorisasi tersendiri. Jangan menyalin checkout k41-core ke direktori publik.

## Dokumentasi

- Keputusan governance dikelola secara terpusat oleh pemilik proyek di k41-core; repositori ini mendokumentasikan implementasi dan kontrak teknis.
- [Rancangan sistem](docs/architecture.md) membahas alur kerja, pilihan teknologi dan keputusan yang masih terbuka.
- [Alur kerja](docs/logic-flow.md) memetakan jalur interaksi, pertanyaan dan penyimpanan data.
- [Integrasi dan skenario penerimaan](docs/integrations.md) menjelaskan cakupan Atlas Compass dan cara menguji integrasi opsional.
- [Aset visual](docs/assets.md) mencatat ilustrasi ruang Main Agent dan prompt pembuatannya.
- [Lisensi](LICENSE) menggunakan GNU GPL versi 3.

## Arah produk dan status

Target produk mencakup Docs/Atlas Compass, RAG pengguna, agent/sub-agent lintas penyedia, Tools dan Monitoring. Penggunaan lokal direkomendasikan; server/online, Docker, Podman dan aplikasi Android merupakan target, bukan kemampuan yang telah diverifikasi. Desktop menggunakan WebUI. Kontrak lokal tidak menyediakan edit koleksi melalui UI atau API. Arah Tools adalah CLI yang dikustomisasi pengguna dengan adapter Python dan Go sebagai target awal; implementasi dan kontrak teknis ditunda. Workspace Monitoring tersedia sebagai baseline lokal opt-in; monitoring website eksternal bukan fitur inti.
