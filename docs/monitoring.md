# Workspace Monitoring

## Workspace Monitoring

Klik kucing, tekan M, atau ketik monitoring di Main Agent untuk membuka Workspace Monitoring. Jalankan server lokal terlebih dahulu. Monitoring bersifat opt-in: semua kategori mati secara bawaan; pilih Pengaturan untuk mengaktifkan kategori dan seluruh atau sebagian target dari registry. Ini bukan monitoring domain atau server eksternal. Daftar domain browser lama tidak digunakan atau dihapus.

Panel menampilkan observasi aktual AI account, RAG, agent, tugas orkestrasi, pemilihan konteks memory, dan resource lokal. Status Healthy berarti operasi terakhir berhasil, bukan jaminan layanan selalu tersedia. Belum teramati berarti belum ada bukti; bukan offline. RAG eksternal tetap bertanggung jawab atas kualitas dan penggunaan model di dalam layanannya.

## Pengaturan alert monitoring

Pilih ambang kegagalan beruntun, latency dan umur observasi (stale), penyimpanan metrik, retensi 1–90 hari serta alert per kategori. Nilai ambang 0 mematikan aturan latency, stale, atau resource. Warning berlaku untuk kegagalan terbaru atau fallback; Critical bila kegagalan beruntun mencapai ambang. Stale menandai data lama, bukan koneksi putus. Tanda seru pada kucing menunjukkan alert belum diakui. Akui alert tidak memperbaiki kondisi; observasi baru dapat memunculkan alert baru. Dashboard diperbarui dengan Refresh, indikator kucing diperiksa setiap 15 detik.

Usage token bersumber dari laporan aktual model yang teramati; bila laporan tidak ada, usage tidak diketahui, bukan estimasi biaya. Metrik AI gateway dan generasi lokal RAG dihitung tanpa menjumlahkan ulang usage agent/task. Usage internal External RAG tidak terlihat. Aktif/nonaktif kategori dan target menentukan observasi baru, bukan menghapus riwayat lama.

## Resource lokal

Aktifkan kategori Local resources untuk mengambil sampel manual atau periodik setiap 15–3600 detik saat server berjalan (0 berarti manual). CPU adalah persentase waktu proses Quo Vadis terhadap satu core selama interval pengukuran; sampel pertama belum mempunyai delta. Peak RSS adalah puncak memori proses yang dilaporkan sistem operasi (jika tersedia), bukan penggunaan RAM seluruh host. Disk adalah persentase penggunaan filesystem tempat data monitoring. Atur ambang masing-masing sesuai kebutuhan. Tidak ada probe situs, domain, remote server, atau inferensi tambahan; monitoring aktif hanya mengambil resource lokal.

## Privasi monitoring

Observasi hanya menyimpan waktu, ID target, kategori, status, latency dan metrik numerik yang diizinkan. Tidak menyimpan prompt, jawaban, dokumen, isi memory, nama akun, URL, kredensial atau pesan exception. Temporary Chat tidak menghasilkan telemetry persisten, termasuk saat agent parallel berjalan. Data lokal berada di `.quo-vadis/monitoring/events.sqlite3` dengan izin privat; maksimum 5000 observasi dan retensi terpilih. Pilih Hapus data untuk menghapus observasi per kategori atau seluruhnya; pengaturan dipertahankan. Data monitoring tidak masuk indeks Atlas Compass. Monitoring tidak menggantikan autentikasi, audit keamanan, atau pengukuran provider. Penyimpanan yang gagal tidak menghentikan inference/retrieval.

## Kontrak lokal dan batas

`GET /api/monitoring` membaca dashboard; POST ke `/api/monitoring/settings`, `/sample`, `/ack` dan `/clear` pada prefix monitoring memperbarui pengaturan, sampel, pengakuan dan retensi data. Endpoint lokal mengikuti pembatasan loopback dan same-origin. Tools belum tersedia. Monitoring eksternal website/domain/server bukan cakupan inti; integrasi tambahan dapat dibahas terpisah. Tidak ada dashboard hosted multi-user, notifikasi eksternal, atau SLA produksi yang diverifikasi.
