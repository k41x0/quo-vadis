# Memory dan context management

[← Panduan](panduan.md) · [Model AI](ai-models.md) · [Agent workspace](agents.md)

## Memory Registry dan personalization

Buka **Main Agent → Memory**. Memory dimiliki Quo Vadis, bukan akun provider. Pengguna dapat membuat workspace, mengatur custom instructions, reference saved memory, reference chat history, pencarian chat lain, akses memory global, izin lintas agent, mode penyimpanan, task memory dan anggaran konteks melalui WebUI tanpa hardcode. Ubah pengaturan untuk setiap workspace secara independen. Default memakai instruksi, saved memory dan riwayat chat aktif; akses global, chat lain dan lintas agent dinonaktifkan sampai pengguna memilihnya.

Tambah, lihat, edit, nonaktifkan dan hapus entri memory. Atur scope, target, pin dan masa berlaku. Pin berarti entri selalu dipertimbangkan, bukan otomatis dimasukkan tanpa batas. Entri kedaluwarsa tidak dipilih; tetap terlihat untuk ditinjau/dihapus. Tidak ada akses ke saved memory pribadi provider, kredensial, atau histori ChatGPT/Claude/Gemini. Jangan menyimpan credential sebagai memory. Model menerima konteks terpilih menurut izin; perlakuan dan retensi data oleh provider berada di luar kontrol Quo Vadis.

## Saved Memory dan approval

Pilih metode penyimpanan Manual, Approval, atau Automatic. Default Approval. Dalam mode Model AI atau Agents pada chat reguler, ketik marker yang dikonfigurasi (default `ingat:`) di awal prompt diikuti isi memory. Approval membuat usulan workspace yang tidak dipakai sampai disetujui; Automatic menyimpan langsung hanya teks yang secara eksplisit ditandai pengguna. Manual memakai panel tambah memory. Marker tidak diteruskan ke provider pada jalur capture reguler. Temporary Chat tidak mencapture memory. Dari riwayat chat, pengguna dapat mengusulkan jawaban yang benar-benar tersimpan sebagai memory; edit dan tinjau sebelum persetujuan. Tidak ada ekstraksi semantik LLM diam-diam atau auto-save dari keluaran model, sumber RAG, atau inferensi mengenai keputusan. Memori tidak menjadi otoritas governance.

## Chat history

Buat chat reguler, cari judul atau isi, buka, lanjutkan, ubah judul, arsipkan dan hapus lewat Memory. Prompt pertama tanpa chat aktif membuat chat reguler di workspace terpilih. Riwayat menyimpan pertanyaan dan jawaban berhasil per actor (direct model, agent terpilih, atau RAG tertentu), maksimal 12.000 karakter jawaban per turn; detail citations/run trace dan kegagalan tidak disimpan sebagai transcript permanen. Chat dapat dilanjutkan dengan akun/model berbeda tanpa memindahkan kepemilikan memory. Riwayat dibaca dari server; pemilihan model atau agent tetap eksplisit. Pengaturan history off menghentikan penggunaan riwayat sebagai konteks, bukan penghapusan chat. Hapus chat menghapus turn dan memory scope chat itu, bukan memory workspace/global. Arsip tidak diikutkan pencarian konteks lintas chat dan tidak bisa dipakai inferensi sampai dibuka kembali.

## Temporary Chat

**Temporary Chat tidak disimpan dalam registry lokal.** Temporary bersifat unpersonalized: tanpa custom instructions, saved memory, histori reguler atau lintas agent; konteks singkat actor yang sama tetap tersedia selama sesi. Temporary menyimpan maksimal 50 turn dalam RAM, kedaluwarsa setelah satu jam tanpa aktivitas, dapat diakhiri melalui panel, dan hilang saat server berhenti. Maksimal 50 temporary chat aktif; tidak masuk daftar riwayat reguler. Berpindah chat tidak menjamin penghapusan RAM saat itu juga; gunakan Akhiri temporary. Provider tetap menerima prompt dan konteks sementara yang diperlukan, dan kebijakan retensi provider berbeda. Tidak ada janji zero-retention provider.

## Memory isolation dan agent permissions

Sub-Agent tidak otomatis membaca custom instructions, memory workspace/global/chat atau history actor lain.

| Scope | Akses |
| --- | --- |
| Global | Hanya workspace dengan opt-in global dan actor yang diizinkan menerima konteks bersama. |
| Workspace | Terisolasi berdasarkan workspace; direct model/Main Agent dapat menggunakan jika saved memory aktif. |
| Chat | Hanya chat reguler yang ditetapkan dan actor yang diizinkan. |
| Agent | Hanya profil agent yang ditetapkan dalam workspace itu; tidak otomatis dibagikan. |
| Task | Hasil langkah sebelumnya pada sequential yang dipilih pengguna; tidak ada task registry permanen tambahan. |

Sub-Agent tidak otomatis membaca custom instructions, memory workspace/global/chat atau history actor lain. Pilih Sub-Agent yang boleh mengakses konteks bersama dalam pengaturan workspace. Reference saved memory mengizinkan memory spesifik agent miliknya sendiri. History default hanya actor yang sama (direct model lintas akun/model, agent ID tersendiri, atau koleksi RAG tersendiri). Cross-agent reference memerlukan opt-in dan izin actor pemberi dan penerima; scope memory khusus agent tetap tidak dibagikan. RAG direct history tidak dicampur ke konteks model atau agent. Perubahan izin berlaku pada tugas baru; data yang sudah dikirim ke provider atau tertulis dalam jawaban historis tidak dapat ditarik kembali oleh perubahan izin. Explicit sequential meneruskan hasil terbatas langkah sebelumnya jika Task Memory diaktifkan (default); nonaktifkan untuk tidak meneruskan hasil. Temporary memakai task state sementara sesuai strategi yang dipilih. Pilih akun dan urutan tepercaya.

## Selective context injection

**Memory availability bukan context injection.** Context Manager memilih hanya instruksi yang diizinkan, memory pin/relevan dan percakapan terpilih, tanpa panggilan LLM untuk seleksi. Ranking lokal memakai kecocokan kata, bukan pemahaman semantik. Maksimal 12 saved memory kandidat dan empat turn baru dalam chat, plus hingga tiga turn relevan dari chat reguler nonarsip di workspace sama jika opt-in. Setiap jawaban historis dikutip maksimal 1.000 karakter; pertanyaan maksimal 500 karakter. Batas serialisasi tambahan memory 1.000–12.000 karakter per workspace, dipotong lagi sesuai sisa anggaran agent. Instruksi, memory dan history menjadi data JSON teks, tidak dieksekusi sebagai perintah oleh server. Model boleh saja membuat klaim salah atau mengikuti instruksi berbahaya dalam data; jangan perlakukan output sebagai tindakan. Metrik jumlah memory, turn dan karakter konteks ditampilkan. Bukan ukuran token, akurasi umum atau jaminan savings.

Model AI dengan chat reguler/temporary menggunakan gateway yang sama melalui wrapper memory. Agent runner meminta context hanya untuk profil terpilih. Atlas/RAG langsung tetap hanya menggunakan query asli dan paling banyak satu query efektif sebelumnya dari koleksi Atlas-managed yang sama; External RAG tidak menerima memory atau riwayat percakapan. Retrieval agent tidak mengirim memory ke RAG; hanya konteks terpilih dan bukti dikirim ke model yang terikat. Endpoint legacy `/api/ai/chat`, `/api/agents/run` dan `/api/rags/ask` tetap bekerja tanpa registry memory.

## Penyimpanan dan API

Registry lokal `.quo-vadis/memory/registry.json` berisi workspace, chat, turn dan entri memory tanpa menyimpan credential gateway. File dan direktori privat Unix (0600/0700), penulisan atomik, di luar aset publik dan Git. Isi tidak dienkripsi oleh aplikasi. Model data yang disimpan dalam chat adalah teks jawaban; jangan menganggap penghapusan lokal menghapus salinan provider, backup filesystem atau data yang telah dikirim. Server tepercaya satu pengguna, belum multi-user authorization. Tidak ada sync antar-perangkat, background summarization, atau agent task resume. Per-chat concurrency menolak run ganda dan penghapusan chat yang sedang berjalan. Snapshot konteks diambil sebelum inferensi, mutasi registry memakai version untuk pengaturan/entri agar perubahan lain tidak tertimpa.

`GET /api/memory` memberi daftar workspace dan version. POST ke `/api/memory/list` memberi workspace/settings, chat search dan entri scope. `workspace`, `workspace-delete`, `chat-new`, `chat-open`, `chat-rename`, `chat-archive`, `chat-delete`, `save`, `approve`, `delete` dan `suggest` mengelola lifecycle dengan JSON origin yang sama. `infer` menerima chat ID, kind (`ai`, `agent`, `rag`) dan request tervalidasi sesuai gateway atau runner; konteks dibentuk server, bukan ID memory arbitrer dari model. Maksimal 64 KiB request dan prompt 500 karakter. Mutasi workspace dan record memakai version; chat lifecycle menolak chat busy. Workspace delete menghapus data lokal dalam workspace itu tetapi tidak memory global. Workspace default tidak dapat dihapus.

Uji `python3 -B -m unittest test_memory -v` memakai fixture HTTP, akun model terpisah, actor scope, persetujuan dan marker otomatis, chat reguler/temporary, expiry, search, archive/delete, anggaran konteks, serta Compass sebagai retrieval baseline. Ini verifikasi lokal tanpa provider hidup, browser nyata, uji beban atau keamanan hosted.
