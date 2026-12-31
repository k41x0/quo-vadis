# Agent workspace

[← Panduan](panduan.md) · [Model AI](ai-models.md) · [Arsitektur](architecture.md)

## Agent Registry dan konfigurasi Sub-Agent

Di Main Agent, buka **Agents**. Tidak ada Sub-Agent bawaan atau jumlah Sub-Agent yang diwajibkan. Gunakan **Konfigurasi Main Agent** untuk memilih akun/model dari katalog dan instruksi sendiri, atau **+ Sub-Agent** untuk membuat profil pilihan. Registrasi, edit, enable/disable dan hapus melalui WebUI tanpa perubahan kode. Main Agent tidak membuat profil secara otomatis. Tidak ada batas jumlah profil yang ditetapkan aplikasi; kapasitas penyimpanan dan ukuran request tetap membatasi.

Setiap profil menyimpan nama, instruksi, keyword kompetensi (maksimal 20 frasa), pilihan akun dan model dari katalog Model Gateway, pilihan satu RAG retrieval yang diizinkan (atau tanpa RAG), status aktif, izin automatic dan batas karakter konteks. Tidak ada model ID manual. Jika akun, katalog, revisi atau RAG berubah, pilih ulang melalui Edit. Agent tidak memiliki kredensial tersendiri. Menonaktifkan atau menghapus profil tidak mengubah akun, model provider atau RAG. Tool registry dan eksekusi tool agent belum tersedia; profil hanya berwenang melakukan inferensi teks dan retrieval yang dipilih. Tidak ada eksekusi shell atau tool dari keluaran model.

## Selective agent routing

**Agent availability bukan agent execution.** Router membaca metadata lokal, tidak mengirim prompt ke seluruh agent. Hanya agent yang terpilih dipanggil; tidak ada inferensi tambahan oleh Main Agent untuk voting atau routing. Tidak perlu menggunakan Sub-Agent untuk setiap tugas.

Pilih mode kerja lalu **Gunakan mode** di panel Agents:

| Mode | Cara memilih |
| --- | --- |
| Direct | Hanya profil Main Agent aktif, tanpa Sub-Agent. |
| Manual | Pilih satu atau beberapa Sub-Agent aktif secara eksplisit dalam urutan yang diinginkan. Main Agent mengoordinasikan tanpa inferensi tambahan. |
| Automatic | Pilih kandidat aktif yang memiliki izin automatic. Router lokal mencocokkan frasa keyword utuh dalam prompt (case-insensitive, normalisasi tanda baca), memberi skor jumlah kata keyword cocok, dan memilih satu skor tertinggi unik. Tanpa cocok, Main Agent aktif mengerjakan langsung; jika seri, berhenti dan minta pilihan manual. |

Automatic adalah routing keyword yang dikonfigurasi pengguna, bukan penilaian semantik oleh model. Kandidat yang tidak dipilih tidak menerima prompt, akses RAG, refresh token atau inferensi. Bila mode atau koneksi terpilih tidak dapat dipakai, sistem tidak berpindah model, akun, agent atau RAG secara diam-diam. Mode Atlas/RAG langsung dan Model AI langsung tetap tersedia.

## Sequential dan parallel execution

Manual dapat menjalankan maksimal delapan Sub-Agent unik per tugas. Sequential mengerjakan sesuai urutan pilihan; setiap langkah berikutnya diberi konteks hasil sebelumnya (maksimal 2.000 karakter jawaban), tidak seluruh riwayat, raw evidence atau konfigurasi agent sebelumnya. Ini berarti hasil yang mungkin berisi data dari RAG sebelumnya dapat diteruskan ke provider berikutnya: pilih urutan dan akun tepercaya secara sadar. Jika langkah gagal, langkah berikutnya tidak dijalankan. Parallel menjalankan langkah independen secara bersamaan (maksimal empat worker), tanpa meneruskan hasil antar-agent. Main Agent mengonsolidasikan hasil menurut urutan rencana dan menampilkan status/sumber per langkah, tanpa panggilan model sintesis tambahan. Tidak ada delegasi rekursif, pemilihan agent dari keluaran model, retry otomatis, background job atau alat eksekusi.

## Context management dan token efficiency

Batas konteks per profil 6.000–16.000 karakter (termasuk serialisasi); respons per langkah ditampilkan maksimal 12.000 karakter. Penggunaan token aktual dilaporkan hanya jika provider mengembalikan data yang valid. Ambang token opsional tersedia untuk sequential: setelah satu panggilan, tugas berhenti sebelum langkah berikutnya jika jumlah token mencapai ambang atau usage tidak dilaporkan. Ini **bukan hard cap token, biaya atau output provider**; satu panggilan dapat melebihi ambang. Parallel tidak memakai ambang token kumulatif. Tidak ada klaim penghematan token berdasarkan fixture. Ukur jumlah panggilan, token aktual, biaya dan kualitas hasil untuk tugas yang sama.

Profil RAG bersifat opt-in. Koneksi RAG harus mendukung retrieval terstruktur; hanya koleksi yang dipilih agent itu dihubungi dengan pertanyaan pengguna dan anggaran bukti 2.000 karakter. Jika tidak ada bukti atau bukti tidak muat, langkah berhenti sebelum inferensi. Instruksi pengguna, pertanyaan, bukti terpilih, dan (khusus sequential) hasil sebelumnya dikirim sebagai JSON teks ke akun model yang dipilih. Bukti dan hasil tidak diperlakukan sebagai operasi oleh server. Model dapat tetap menghasilkan klaim tidak akurat; sumber yang ditampilkan adalah evidence yang diberikan ke model, bukan jaminan validasi sitasi atau perlindungan sempurna terhadap prompt injection. Mode Atlas tetap mempunyai kontrak retrieval dan jawaban tersendiri.

## Penyimpanan dan API agent

Registry tersimpan di `.quo-vadis/agents/registry.json`, file privat owner-only pada Unix, penulisan atomik, di luar Git maupun aset publik. Instruksi tidak dienkripsi. Hanya referensi katalog dan koleksi disimpan, bukan credential atau histori chat. Konfigurasi dipakai bersama oleh tab di server lokal; belum ada multi-user authorization. Task melalui WebUI dapat memakai [memory workspace](memory.md) yang diizinkan hanya untuk agent terpilih; legacy run tetap tanpa memory. Task memakai snapshot profil ketika request dimulai; perubahan profil berikutnya berlaku pada tugas baru, bukan pembatalan inferensi yang tengah berjalan. Gateway memeriksa koneksi model sebelum panggilan; pencabutan akun tidak membatalkan panggilan yang sudah dikirim. Dua task agent dapat berjalan bersamaan secara lokal; task lain ditolak sementara. Permintaan maksimum 64 KiB, prompt 500 karakter. Waktu jaringan mengikuti connector; belum ada cancel, streaming atau resume tugas.

- `GET /api/agents`: registry dan version revisi.
- `POST /api/agents/save`: `version`, objek `profile`, opsional `id` (main atau ID profil untuk edit).
- `POST /api/agents/enable`: `version`, `id`, `enabled`.
- `POST /api/agents/delete`: `version`, `id`.
- `POST /api/agents/run`: `version`, `query`, `mode`, `strategy`, `selected` (ID kandidat atau daftar manual), opsional `token_budget`. Direct mengirim daftar kosong. Hasil memuat routing, jumlah model calls, usage diketahui, per-step status dan evidence. Mutasi registry menolak versi kedaluwarsa. Preflight memeriksa seluruh binding yang terpilih sebelum memanggil provider.

Pengujian `python3 -B -m unittest test_agents -v` memakai provider fixture HTTP loopback dan Atlas Compass; daftar 20 Sub-Agent, satu inferensi terpilih, 19 tidak dipanggil; direct dengan nol Sub-Agent; manual, no-match, tie, stale references, disable/delete, origin rejection, sequential stop dan parallel overlap; retrieval Compass terpilih dan pelaporan token. Ini baseline lokal, bukan uji live model, remote provider, beban atau keamanan hosted. Agent registry tidak mengubah kontrak, knowledge atau profil Atlas-managed/External RAG.
