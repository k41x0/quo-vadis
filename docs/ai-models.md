# Integrasi model AI

[← Panduan penggunaan](panduan.md) · [Arsitektur](architecture.md)

## Kelola akun dan pilih model AI

Klik **Model AI** di ruang Main Agent. Pilih **Tambah akun API** untuk koneksi native, standar atau custom, atau **Continue with ChatGPT** untuk login resmi yang tersedia pada aplikasi open-source lokal. Pilih akun, pilih model dari katalog aktual akun itu, kemudian **Gunakan model**. Tidak ada kolom model ID manual atau perubahan kode pengguna. Model berbeda bisa memiliki kemampuan yang berbeda; katalog bukan jaminan bahwa semua model mendukung jawaban teks.

Satu provider dapat memiliki beberapa akun dengan label, kredensial, katalog dan ID pilihan terpisah. Gunakan **Refresh katalog** untuk memperbarui pilihan berdasarkan akses akun; model yang tidak lagi dikembalikan provider tidak dapat dipakai. **Sembunyikan/Tampilkan model** mengatur ketersediaan pilihan secara lokal, bukan membuat atau menghapus model provider. **Edit** memvalidasi label, koneksi dan kredensial baru; endpoint native tidak dapat diubah. Bila endpoint non-native berubah, masukkan kembali kredensial (atau kosongkan untuk tanpa autentikasi) agar rahasia lama tidak dikirim secara otomatis. **Hapus akun** hanya menghapus profil lokal. Tidak ada perpindahan akun atau model otomatis ketika gagal.

Mode Model AI adalah inferensi teks terpisah dari mode Atlas/RAG. Jalur legacy satu prompt tetap tersedia; WebUI chat dapat menggunakan [Memory Manager](memory.md) dengan instruksi, memory dan riwayat terpilih sesuai izin. Model langsung tidak menerima koleksi RAG, alat atau instruksi agent secara otomatis. Pilih **Atlas / RAG** untuk kembali ke koleksi yang diinginkan. Perintah lokal tetap dapat dipakai. Model picker langsung bukan runtime agent atau integrasi RAG-model gabungan. Untuk konfigurasi profil agent yang menggabungkan gateway dan retrieval RAG secara eksplisit, gunakan [Agent workspace](agents.md).

## Connector model AI

| Connector | Katalog | Inferensi |
| --- | --- | --- |
| OpenAI API | model list dengan API key | Chat Completions |
| Claude API | model list dengan API key | Messages |
| Gemini API | model list dengan API key, filter kemampuan generateContent | GenerateContent |
| Standard API | OpenAI-compatible `GET /models` | `POST /chat/completions` |
| Custom JSON adapter | Mapping katalog GET | Mapping prompt POST |
| ChatGPT account | katalog akun OAuth, model yang diperuntukkan picker | Responses API streaming, keluaran teks |

Native connector memakai endpoint resmi tetap. Standard API dan Custom adapter dapat menunjuk layanan lokal atau remote yang diizinkan. Model Gateway memakai kontrak yang berbeda sesuai provider; tidak menjanjikan kompatibilitas parameter/fitur universal. API key tetap alternatif, bukan satu-satunya mekanisme. MCP tool integration tidak termasuk dalam kontrak inferensi ini.

### Local dan remote

Untuk layanan lokal isi base URL, misalnya `http://127.0.0.1:9000/v1`, tanpa trailing slash, kredensial dalam URL, query atau fragmen. HTTP hanya di loopback port berbeda dari Quo Vadis. Untuk Standard/Custom remote gunakan HTTPS port 443 dan operator server menyetujui base URL serta IPv4 publik (bukan alamat privat) melalui environment JSON. Contoh placeholder:

```sh
export QV_AI_REMOTE_ENDPOINTS='{"https://model.example.com/v1":"PUBLIC_IPV4"}'
python3 serve.py
```

Konfigurasi operator bukan perubahan source code. Remote pin tidak mengikuti DNS runtime atau redirect; sertifikat hostname tetap diverifikasi. Endpoint native yang dikenal memakai HTTPS dan verifikasi sertifikat normal. Tidak membuka akses otomatis ke jaringan internal, proxy, atau arbitrary URL. Pemakai lokal harus memercayai layanan loopback.

### Custom adapter

Provider custom wajib memiliki katalog yang dapat ditemukan. Mapping deklaratif berikut menetapkan GET katalog dan POST prompt ke base URL yang sama. Path JSON menunjuk key objek (tanpa ekspresi, wildcard, array index atau kode).

```json
{
  "list_path": "/catalog",
  "models": "/items",
  "id": "/slug",
  "name": "/title",
  "chat_path": "/generate",
  "model_field": "modelRef",
  "prompt_field": "question",
  "answer": "/result/reply"
}
```

Contoh katalog adalah `{"items":[{"slug":"service-model","title":"Model layanan"}]}`. Pengguna memilih judul dari katalog; server mengirim ID yang sesuai dengan key pilihan opaque. Custom service menyediakan format respons, bukan pengguna mengetik ID model. Respons inferensi harus memuat teks pada path answer. Parameter lanjutan, kemampuan multi-modal dan tool calls tidak diimplementasikan.

## Login resmi ke provider AI

Untuk login ChatGPT lokal pasang dependensi opsional verifikasi token, kemudian jalankan server:

```sh
python3 -m pip install -r requirements-ai-login.txt
python3 serve.py
```

Di Model AI, klik **Continue with ChatGPT** untuk membuka tautan OAuth resmi pada tab lain. Login dengan akun dan workspace yang kamu inginkan, setujui izin penggunaan paket yang memenuhi syarat, lalu kembali dan **Muat ulang daftar**. Jika tidak memenuhi syarat atau izin ditolak, profil tidak disimpan. Untuk menambah akun lain ulangi login baru; untuk akun tersimpan gunakan **Login ulang**, yang memverifikasi identitas dan client registration lama. Memilih akun lain tidak logout dari akun sebelumnya.

Server memvalidasi state satu kali, nonce, PKCE, tanda tangan ID token menggunakan JWKS penerbit, issuer, audience, expiry, identitas akun dan izin inferensi. Refresh token diputar saat perlu dengan penyimpanan atomik; logout mencoba mencabut sesi renewable, menghapus token lokal dan mempertahankan registrasi untuk login ulang. Bila revokasi remote tidak dikonfirmasi, putuskan aplikasi secara manual di pengaturan ChatGPT. Profil login tidak memberi akses ke histori chat ChatGPT. Implementasi memakai jalur lokal open-source resmi, bukan scraping web, cookie atau password.

Akun ChatGPT menggunakan akses paket jika pemberi izin memenuhi persyaratan provider; bukan jaminan penggunaan gratis, tidak terbatas, atau setara seluruh fitur ChatGPT. Connector login provider lain hanya ditambahkan sesuai API, persetujuan dan eligibility resmi. OAuth Claude linked billing memerlukan integrasi organisasi terdaftar dan belum diimplementasikan; Gemini account login belum diimplementasikan. Jangan menganggap login identitas sebagai akses inferensi.

Referensi resmi: [Sign in with ChatGPT](https://developers.openai.com/siwc/token-sharing-open-source), [registration](https://developers.openai.com/siwc/token-sharing-open-source/sign-in), [accounts](https://developers.openai.com/siwc/token-sharing-open-source/profiles-and-sessions), [model discovery dan Responses](https://developers.openai.com/siwc/token-sharing-open-source/models-and-inference), [preview limits](https://developers.openai.com/siwc/token-sharing-open-source/preview-limitations).

## Penyimpanan, API dan batas pengujian

Akun, katalog, dan credential disimpan terpisah dari Atlas di `.quo-vadis/ai/accounts.json`, di luar aset publik dan Git. Di Unix direktori dan file bersifat owner-only (0700/0600), penulisan atomik. Credential tidak dienkripsi oleh aplikasi pada disk; gunakan akun sistem dan penyimpanan tepercaya. Tidak ditampilkan dari API, tidak dicatat atau disimpan di browser. Seluruh tab yang dapat mengakses server lokal menggunakan registry yang sama; belum ada autentikasi/isolasi pengguna hosted. Multi-account provider bukan multi-user Quo Vadis.

`GET /api/ai` mengembalikan profil tanpa credential atau model ID provider. `POST /api/ai/save`, `update`, `refresh`, `model` (sembunyikan/tampilkan), `delete`, `login`, `disconnect` dan `chat` menangani operasi JSON origin yang sama. Pilihan chat mengacu pada ID akun, revisi dan key model yang dibuat server; model yang tidak terdaftar, tersembunyi, stale atau akun terputus ditolak. Pemrosesan RAG tetap melalui kontrak Atlas. Tidak ada retry/fallback inferensi otomatis atau eksekusi tool. Metrik token tersedia hanya jika dilaporkan provider.

Pengujian `python3 -B -m unittest test_ai -v` mencakup fixture HTTP loopback, custom mapping, koneksi HTTPS TLS lokal dengan validasi hostname dan pin policy, native API shape, pemisahan akun, lifecycle, OAuth state/nonce/tanda tangan/refresh/revoke dengan token fixture, serta stream terminal. Uji fixture bukan bukti live login, inferensi produksi, keamanan hosted atau penghematan token. Batas query 500 karakter, katalog hingga 500 model per profil (maksimal sepuluh halaman), maksimum 50 profil, response body 2 MiB per operasi, timeout jaringan 15 detik dan deadline baca 60 detik; halaman dan operasi registry lokal diserialisasi. Respons teks hanya ditampilkan setelah sukses, termasuk stream ChatGPT.
