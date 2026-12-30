# Tambahkan tool ke Quo Vadis

[← Panduan penggunaan](panduan.md) · [Integrasi RAG](atlas-rag.md)

## Cara mengintegrasikan tool sendiri ke Quo Vadis

1. Buat [salinan uji](panduan.md#sebelum-mengikuti-tutorial-pengembang) dan pilih ID unik untuk alat.
2. Di `tools/desktop.js`, daftarkan judul di `titles`, ikon di `sprites` dan fungsi di `panels`. Tambahkan tombol dengan `data-open` yang berisi ID itu ke `#programs`.
3. Di `public/app.js`, tambahkan perintah di `run` yang memanggil `openPanel` dengan ID yang sama.
4. Uji dari Tools dan Main Agent. Untuk alat berbasis API atau CLI, jalankan operasi yang memerlukan kredensial melalui server.

Contoh **Hitung Kata** di bawah memakai data lokal dan hanya tersedia setelah kamu menambahkan kodenya.

## Pilih cara integrasi

| Bentuk alat yang kamu punya | Cara menghubungkannya |
| --- | --- |
| Fungsi JavaScript yang mengolah masukan lokal | Gunakan panel browser seperti contoh Hitung Kata di bawah. |
| WebUI mandiri | Buat ikon yang membuka alamat WebUI yang sudah kamu tentukan. Alat tetap berjalan sendiri. |
| Layanan API | Panel meminta operasi tertentu ke server Quo Vadis. Server menghubungi alamat layanan yang telah dikonfigurasi. |
| CLI | Buat fungsi server yang menjalankan program tertentu dengan argumen tervalidasi dan membaca hasil terstruktur. |

## Contoh lengkap di browser

### 1. Buat panel dan ikon

Tambahkan kode berikut di akhir [tools/desktop.js](../tools/desktop.js). File ini dimuat setelah [public/app.js](../public/app.js), jadi `panels`, `titles`, `sprite` dan `element` sudah tersedia. Gunakan ID unik yang sama untuk judul, panel, dan tombol. Contoh ini meminjam ikon Catatan.

```js
titles.hitung = 'Hitung Kata';
sprites.hitung = sprites.notes;

panels.hitung = function (initial = '') {
  const field = element('textarea', '');
  field.setAttribute('aria-label', 'Teks yang akan dihitung');
  field.placeholder = 'Tempel teks di sini…';
  field.value = initial;
  const output = element('p', '');
  output.setAttribute('role', 'status');

  function update() {
    const words = field.value.match(/\S+/gu) || [];
    output.textContent = words.length + ' kata';
  }

  field.addEventListener('input', update);
  content.append(field, output);
  update();
  field.focus();
};

const countButton = element('button', '');
countButton.dataset.open = 'hitung';
countButton.append(sprite('hitung'), titles.hitung);
$('#programs').append(countButton);
```

Muat ulang Quo Vadis lalu buka **Tools → Hitung Kata**. Ketik `Halo Quo Vadis`. Panel harus menunjukkan **3 kata**. Spasi berulang dan baris baru dihitung sebagai pemisah. Teks kosong menghasilkan **0 kata**. Seluruh operasi berjalan di tab tersebut.

Tombol memakai `data-open` agar penanganan klik dan penutupan dialog mengikuti pola aplikasi. Kamu tidak perlu mengubah dock kantor. Gunakan nama baru untuk variabel tingkat atas agar tidak bertabrakan dengan skrip yang sudah ada.

### 2. Tambahkan pintasan Main Agent

Di [public/app.js](../public/app.js), cari `showAgent()` lalu fungsi `run(input)`. Letakkan kode berikut sesudah deklarasi `const cmd` dan sebelum pemeriksaan perintah `panduan`.

```js
const countCommand = cmd.match(/^hitung kata(?:\s+(.+))?$/i);
if (countCommand) return openPanel('hitung', countCommand[1] || '');
```

Kirim `hitung kata Halo Quo Vadis` di Main Agent. Panel yang sama harus terbuka dengan hasil **3 kata**. Perintah `hitung kata` tanpa argumen membuka kolom kosong. Untuk teks panjang, gunakan panel langsung karena kolom perintah Main Agent dibatasi 500 karakter.

### 3. Uji dan sesuaikan

- Buka dan tutup panel beberapa kali. Pastikan hanya ada satu ikon dan satu hasil per masukan.
- Coba teks seperti `<b>contoh</b>`. Panel harus memperlakukannya sebagai teks. Gunakan `element` atau `textContent` untuk keluaran dari pengguna dan layanan eksternal.
- Periksa bahwa ikon baru terjangkau di layar ponsel dan **Tools → Monitoring** tetap berfungsi. Bila daftar bertambah panjang, sesuaikan tata letak dan gulir `#programs` di [rooms.css](../public/rooms.css).
- Ganti fungsi `update` dengan operasi milikmu. Jika perlu mencatat aktivitas, simpan ringkasan seperlunya. Hindari menyimpan isi dokumen atau rahasia di riwayat.

## Bila tool sudah memiliki WebUI

Untuk membuat peluncur sederhana, tambahkan contoh berikut di akhir [tools/desktop.js](../tools/desktop.js). Ganti alamat contoh dengan alamat WebUI milikmu yang sudah berjalan. Jalankan alat itu secara terpisah. Peluncur hanya membuka tab baru.

```js
const launch = element('button', '');
launch.append(sprite('tools'), 'Alat saya ↗');
launch.onclick = () => window.open('http://127.0.0.1:9090/', '_blank', 'noopener,noreferrer');
$('#programs').append(launch);
```

Alamat `127.0.0.1` mengarah ke perangkat yang membuka browser. Jika pengguna mengakses workspace dari perangkat lain, tentukan alamat layanan yang memang bisa diakses pengguna tersebut.

## Bila tool memiliki API atau CLI

Untuk tool berbasis API atau CLI, buat satu rute khusus di server Quo Vadis dan panggil dari panel. Validasi input, panggil layanan atau program yang sudah ditetapkan, lalu kembalikan hasil terstruktur. Quo Vadis belum menyediakan endpoint generik untuk menjalankan tool.

1. Tentukan masukan dan keluaran. Contoh operasi `hitung` menerima `{"text":"Halo Quo Vadis"}` dan mengembalikan `{"words":3}`. Pisahkan pratinjau dari tindakan yang mengubah data.
2. Buat penangan khusus untuk operasi tool di [server lokal](../serve.py). Sesuaikan jalur, nama kolom dan bentuk respons. Periksa asal permintaan, ukuran data, tipe dan panjang masukan. Rute tanya jawab Atlas hanya menerima operasi koleksi.
3. Untuk API, gunakan alamat tujuan tetap dan simpan kredensial di server. Untuk CLI, pilih executable dan operasi di kode server, kirim data melalui input standar atau argumen terpisah, periksa kode keluar dan batasi waktu serta ukuran hasil. Hindari menjalankan perintah shell bebas yang berasal dari percakapan.
4. Dari panel, panggil rute yang sama untuk jalur manual dan perintah agent. Untuk operasi jarak jauh gunakan tombol **Jalankan** agar permintaan tidak terkirim setiap kali pengguna mengetik. Tampilkan kesalahan koneksi secara terpisah dari hasil kosong.
5. Uji dengan data fiktif. Coba input kosong, respons salah format, layanan terputus, dan klik berulang. Untuk tindakan eksternal, tampilkan sasaran serta dampaknya dan periksa izin sebelum eksekusi. Untuk pekerjaan panjang, gunakan ID pekerjaan untuk memeriksa progres tanpa mengirim ulang.
