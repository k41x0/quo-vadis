# Format paket Atlas

## Format paket Atlas untuk RAG sendiri

Unggah satu ZIP berisi **4–23 berkas UTF-8**. Tiga berkas JSON wajib mendeskripsikan koleksi, konsep dan relasinya. Tambahkan 1–20 sumber Markdown sebagai bukti jawaban. Isi `schema_version` dengan string `"1.0.0"` pada ketiga JSON. Atlas membuat indeks dan menghitung SHA-256 sendiri.

[Unduh contoh ZIP di server lokal](http://127.0.0.1:4141/api/rags/template.zip) · [Lihat empat berkas contoh](../atlas/examples/atlas-toko/) · [Cara memasang di Atlas](atlas-rag.md) · [Dasar rancangan](integrations.md#dasar-kontrak-paket)

## Struktur folder dan jumlah berkas

Satu paket berisi 4–23 berkas, yaitu tiga JSON dan 1–20 dokumen Markdown. Letakkan `manifest.json` di akar ZIP. Jangan membungkusnya dalam folder bernama koleksi.

```text
manifest.json
knowledge/
  concepts.json
  concept-mappings.json
resources/
  pengiriman.md
```

| Berkas | Jumlah | Fungsi |
| --- | --- | --- |
| `manifest.json` | 1 | Identitas, versi sumber dan inventaris dokumen. |
| `knowledge/concepts.json` | 1 | 1–1.000 konsep dengan ID tetap, label, alias, cakupan dan pemilik utama. |
| `knowledge/concept-mappings.json` | 1 | 1–5.000 relasi dari konsep ke dokumen. |
| `resources/<nama>.md` | 1–20 | Teks yang boleh dikutip. Satu berkas bisa menjadi pemilik beberapa konsep. |

### Batas ukuran upload ZIP

Versi lokal saat ini tidak menerapkan batas byte tetap pada berkas ZIP, JSON atau Markdown. Jumlah berkas dan aturan struktur tetap berlaku; kapasitas praktis bergantung pada RAM dan disk. Impor hanya dari sumber tepercaya. Gunakan kompresi Deflate atau tanpa kompresi. Hanya dua entri folder kosong `knowledge/` dan `resources/` yang boleh ikut. Hapus berkas tersembunyi, indeks hasil build, symlink, enkripsi dan jalur ganda.

## Variabel wajib untuk RAG

Manifest memakai `schema_version`, `id`, `name`, `description`, `provenance` dan `resources`. Daftar konsep memakai `schema_version` dan `concepts`. Daftar relasi memakai `schema_version` dan `mappings`.

Gunakan persis nama kolom di bawah. Semua kolom wajib, termasuk `description` dan `aliases` yang boleh bernilai `""` dan `[]`. Setiap nilai teks berupa string satu baris tanpa spasi di tepi. Kunci tambahan atau berulang ditolak. ID konsep dan sumber peka huruf besar, sepanjang 1–64 karakter huruf Latin ASCII atau angka, dengan tanda hubung tunggal antarkelompok. Gunakan ID stabil untuk konsep dan sumber pada revisi paket yang disiapkan di luar Atlas.

### Identitas di manifest.json

```json
{
  "schema_version": "1.0.0",
  "id": "atlas-toko",
  "name": "Panduan Toko",
  "description": "Jadwal pengiriman pesanan toko.",
  "provenance": {"source": "Buku operasional toko", "revision": "2026-12-01"},
  "resources": [
    {"resource_id": "pengiriman", "path": "resources/pengiriman.md", "title": "Ekspedisi toko"}
  ]
}
```

| Kolom | Aturan |
| --- | --- |
| `id` | Unik, maksimum 64 karakter. Awali dengan `atlas-`, lalu huruf kecil ASCII atau angka dengan tanda hubung tunggal antarkelompok. `atlas-compass` khusus panduan bawaan. |
| `name`, `description` | Nama unik hingga 48 karakter, deskripsi hingga 280 karakter. Nama dibandingkan tanpa membedakan huruf besar dan kecil. |
| `provenance.source`, `provenance.revision` | Asal dokumen dan revisi yang dapat ditelusuri, masing-masing hingga 160 karakter. Ganti revisi ketika isi berubah. |
| `resources[]` | Satu objek per berkas. `resource_id` dan `path` masing-masing unik. `title` dan `path` hingga 180 karakter. |
| `resources[].path` | Jalur relatif `resources/<nama>.md`. Nama hanya memakai huruf kecil ASCII atau angka dengan tanda hubung tunggal antarkelompok. Semua berkas harus terdaftar dan tersedia. |

### Konsep di knowledge/concepts.json

```json
{
  "schema_version": "1.0.0",
  "concepts": [
    {
      "concept_id": "GC-001",
      "label": "Jadwal pengiriman",
      "aliases": ["hari kirim", "waktu ekspedisi"],
      "scope": "Pengiriman pesanan reguler",
      "canonical_owner": "pengiriman"
    }
  ]
}
```

- `concept_id` unik di dalam koleksi. `label` adalah istilah utama, maksimum 120 karakter.
- `aliases` berisi 0–24 sebutan lain, masing-masing maksimum 120 karakter. Jika dua konsep memakai sebutan sama, Main Agent meminta ID sebelum menjawab.
- `scope` menjelaskan batas makna dalam maksimum 280 karakter. Isikan pembeda yang berguna saat nama bertabrakan.
- `canonical_owner` menunjuk satu `resource_id` di manifest. Gunakan dokumen yang berwenang menjawab konsep tersebut.

### Relasi di knowledge/concept-mappings.json

```json
{
  "schema_version": "1.0.0",
  "mappings": [
    {"concept_id": "GC-001", "target_id": "pengiriman", "role": "canonical-owner"}
  ]
}
```

Setiap `concept_id` harus ada di daftar konsep. Setiap `target_id` harus cocok dengan `resource_id` di manifest. Pasangan konsep dan target harus unik. Setiap sumber harus muncul dalam setidaknya satu relasi.

| Nilai `role` | Arti |
| --- | --- |
| `canonical-owner` | Wajib tepat satu per konsep. `target_id` harus sama dengan `canonical_owner`. |
| `supporting` | Sumber pendukung opsional. API memberi daftar ID pendukung saat konsep cocok; pertanyaan berkualifikasi dapat mengambil petikan pendukung bila relevan. |
| `cross-reference` | Rujukan silang opsional. Relasi ini tidak memberikan kewenangan sebagai pemilik utama. |

Untuk menambah sumber kedua yang menjelaskan pengecualian pengiriman, buat `resources/libur.md`, daftarkan sebagai `libur` di manifest lalu tambahkan `{"concept_id":"GC-001","target_id":"libur","role":"supporting"}` ke `mappings`. Tambahkan konsep baru jika dokumen itu juga menjawab topik tersendiri.

### Bukti di resources/pengiriman.md

```md
# Jadwal pengiriman

Pesanan reguler dikirim setiap Selasa pukul 09.00 WIB.
```

Sertakan sedikitnya satu paragraf yang bisa diambil. Gunakan judul spesifik yang sesuai dengan label konsep. Blok kode berpagar dan judul tanpa isi tidak cukup. Bagi bahasan panjang dengan subjudul agar nomor baris pada kutipan mudah diperiksa.

## Cara membuat dan menguji ZIP

Dari direktori proyek, jalankan dua perintah ini untuk mengemas salinan contoh. Untuk paket sendiri, sesuaikan direktori dan nama ZIP. Perintah memakai Python standar.

```sh
cd atlas/examples/atlas-toko
python3 -m zipfile -c ../atlas-toko.zip manifest.json knowledge resources
```

Buka **Atlas → + Tambah RAG → Paket Atlas**. Pilih ZIP dan periksa pratinjau. Contoh harus menampilkan 1 sumber, 1 konsep dan 1 relasi. Klik **Simpan RAG**, buka **Tanya Panduan Toko** lalu kirim `hari kirim`. Periksa bahwa jawabannya menyebut Selasa dan merujuk `resources/pengiriman.md`. Ulangi dengan `GC-001` untuk menguji ID.

## Pencarian, integritas dan revisi sumber

Atlas memeriksa struktur dan isi sebelum menyimpan. Server membentuk indeks ID dan label serta indeks teks di memori sesuai kebutuhan. ID persis didahulukan, lalu label atau alias setelah normalisasi Unicode, kapitalisasi dan spasi. Kecocokan ID atau alias persis membatasi bukti ke pemilik utama. Untuk pertanyaan berkualifikasi, label atau alias beberapa kata dengan relasi supporting dapat mengarahkan pencarian ke pemilik utama dan sumber pendukung yang relevan. Pertanyaan bebas menggunakan pencarian kata di seluruh sumber koleksi aktif. Periksa sumber sebelum memakai hasilnya.

Server menghitung `snapshot_sha256` dari daftar jalur dan SHA-256 setiap berkas. JSON memakai UTF-8 dengan kunci terurut tanpa spasi pemisah. Markdown memakai byte asli. Urutan entri ZIP, waktu dan kompresi tidak mengubah hasil. Sidik jari mendeteksi perubahan isi tanpa membuktikan identitas penerbit.

RAG terdaftar tidak bisa diedit atau ditimpa. Saat membuat revisi ZIP di luar Atlas, perbarui `provenance.revision` jika isi berubah. Periksa ZIP lewat pratinjau dan tambahkan sebagai koleksi baru dengan nama serta ID paket unik. Jika ingin memakai kembali identitas lama, penghapusan eksplisit diperlukan; lihat [pengelolaan koleksi](atlas-rag.md#pilih-atau-hapus-koleksi). Nomor `revision` pada profil API tetap dibaca untuk kompatibilitas klien dan pemeriksaan versi saat bertanya atau menghapus; bukan izin edit.

## Cakupan aturan

Kontrak ini berlaku untuk **Paket Atlas**. **Impor cepat** menghasilkan metadata otomatis dari berkas sederhana. **External RAG** memakai [kontrak connector](external-rag.md) atau [HTTP lokal lama](atlas-rag.md#sambungkan-layanan-rag-lokal) dan mengelola indeks sendiri. [Compass](../atlas/atlas-compass/README.md) memakai format konsep yang sama dengan izin khusus untuk membaca panduan terdaftar dari repositori. ZIP pengguna hanya boleh merujuk `resources/` di dalam paketnya.
