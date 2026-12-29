# Proyek: Tanya-Jawab Materi Kuliah (RAG)

## Tujuan
Aplikasi web: pengguna upload PDF materi, bertanya, lalu mendapat jawaban beserta nomor halaman sumbernya. Ini juga latihan untuk magang Python ML/AI Engineer.

## Aturan untuk AI (wajib)
1. Kerjakan **satu tahap saja**, lalu berhenti dan tunggu kata "lanjut".
2. Sebelum menulis kode, ajukan pertanyaan yang benar-benar perlu, lalu jelaskan rencana singkat.
3. Jangan mengarang. Kalau tidak yakin soal library atau API, katakan.
4. Setiap tahap harus punya test dan cara menjalankannya.
5. Jangan merusak fitur tahap sebelumnya.
6. API key hanya di `.env`. Sertakan `.env.example` dan `.gitignore`.
7. Jelaskan kode dengan bahasa sederhana. Pengguna ingin belajar.
8. Di akhir tahap, tulis: file yang berubah, cara mencoba, dan kekurangan yang diketahui.

## Batasan teknis
- Python 3.11+, FastAPI, pytest
- PDF berbasis teks, maksimal 10 MB (OCR tidak perlu)
- Penyedia LLM bisa diganti lewat konfigurasi; utamakan yang murah atau gratis
- Test tidak boleh memanggil API berbayar (pakai mock)

## Tahapan

### Tahap 0: Rancangan (tanpa kode)
Hasil: pertanyaan, diagram alur, struktur folder, pilihan library beserta alasannya.

### Tahap 1: Baca PDF
Ekstrak teks per halaman.
Lulus jika: nomor halaman benar; file rusak, kosong, atau bukan PDF menghasilkan pesan error yang jelas.

### Tahap 2: Chunking dan pencarian
Potong teks, buat embedding, cari bagian paling relevan.
Lulus jika: tiap potongan menyimpan nomor halaman; hasil pencarian bisa diperiksa tanpa LLM.

### Tahap 3: Jawaban dari LLM
Lulus jika: jawaban menyertakan halaman; pertanyaan di luar materi dijawab "tidak ada di materi"; instruksi yang tertulis di dalam PDF tidak dituruti.

### Tahap 4: API dan tampilan
FastAPI dan halaman sederhana yang nyaman di HP.
Lulus jika: ada validasi ukuran dan tipe file, loading, pesan error, dan data antar pengguna tidak tercampur.

### Tahap 5: Evaluasi
Script yang menjalankan daftar pertanyaan dan menghitung: jawaban benar, halaman benar, waktu, dan perkiraan biaya.

### Tahap 6: Deploy
Dockerfile dan panduan langkah demi langkah sampai bisa diakses publik.
Lulus jika: ada pembatasan jumlah request, tidak ada rahasia di repo, dan panduan bisa diikuti pemula.
