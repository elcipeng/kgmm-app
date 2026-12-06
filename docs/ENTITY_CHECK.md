# Mengecek pekerjaan Belva di web

Empat bagian: `CONTRACT.md`, ekstraksi visual ke `data/image.ttl`,
`ontology/shapes.ttl`, dan API/halaman Entity View.

## Jalankan aplikasi

Dari folder utama proyek, buka dua terminal PowerShell. Port 3000 di laptop saat
pengerjaan dipakai Grafana, jadi gunakan port 3001. Jangan menutup aplikasi lain.

Terminal backend:

```powershell
backend\.venv\Scripts\python -m uvicorn app.main:app --app-dir backend --reload --port 8000
```

Terminal frontend:

```powershell
cd frontend
node node_modules/next/dist/bin/next dev --port 3001
```

Buka <http://localhost:3001/entity>. API memakai <http://localhost:8000> sesuai
`NEXT_PUBLIC_API_URL`. Backend menerima origin localhost/127.0.0.1 pada port
3000 dan 3001; daftar dapat diganti dengan `CORS_ORIGINS` di `.env`.
Jika backend tidak bisa dihubungi, cek <http://localhost:8000/api/health> dan
pastikan kedua terminal masih berjalan. Tidak perlu Docker untuk mode memory.

## Urutan pemeriksaan

| Hal yang dicek | Langkah | Hasil yang diharapkan |
|---|---|---|
| Entity View | Buka `/entity`, ketik `China`, klik Buka entitas | Label China, URI, koneksi masuk dan kartu bukti visual |
| Relasi visual | Buka `/entity/Indonesia` | Bukti yang benar-benar menampilkan Indonesia, termasuk grafik mineral GCMO2026 |
| Detail aset | Masukkan `kgr:BSET2024_FIGURE_1.6` | Atribut RDF, gambar kimia katoda, caption asli, deskripsi AI terpisah |
| Diagram | Masukkan `kgr:BSET2024_FIGURE_1.17` | Diagram rantai pasok, bukan grafik batang |
| Grafik tanpa nomor | Masukkan `kgr:GCMO2026_p154_C1` | Grafik konsentrasi nickel, sumber halaman PDF 154 |
| Dokumen sumber | Pada kartu bukti klik Buka halaman sumber | PDF asli terbuka dengan `#page=N`, menggunakan nomor halaman PDF |
| Navigasi | Klik entitas/aset yang menjadi nilai properti RDF | Halaman entitas/aset terkait terbuka |
| Tidak ditemukan | Masukkan `TidakAda987654` | Pesan entitas tidak ditemukan |
| Data belum lengkap | Pilih entitas yang hanya ada di seed | Pemberitahuan seed; tidak dibuat atribut/bukti palsu |

Tipe dan atribut entitas domain menunggu `data/entity.ttl` milik Aydin.
Walaupun file itu belum ada, koneksi `depicts` dan bukti visual sudah dapat dilihat;
label sementara berasal dari CSV seed dan ditandai di halaman.

Data baru pada mode memory dimuat dengan restart backend atau:

```powershell
Invoke-RestMethod -Method Post http://localhost:8000/api/admin/reload
```

## Buat ulang visual dan periksa RDF

PDF di `corpus/pdf/` harus bernama `IEA_BSET2024.pdf`, `IEA_GEVO2026.pdf`, dan
`IEA_GCMO2026.pdf`. Script memeriksa SHA-256 sebelum merender. Hasil saat pengerjaan:
47 visual bernomor dan 31 visual tanpa nomor; 76 Chart dan 2 Diagram.
Cache VLM dibuat melalui inspeksi gambar oleh ChatGPT pada sesi pengerjaan ini.
Confidence 0,85 adalah penilaian kualitatif, bukan probabilitas terkalibrasi.
Tidak ada panggilan ke API VLM berbayar saat membuat cache tersebut.

```powershell
backend\.venv\Scripts\python scripts/extract_images.py
backend\.venv\Scripts\python scripts/check_data.py
backend\.venv\Scripts\python scripts/validate_shacl.py --allow-incomplete
backend\.venv\Scripts\python -W ignore -m unittest discover -s tests -v
```

Jika crop atau sumber berubah, hash cache ditolak; periksa ulang gambar sebelum
mengganti anotasinya. VLM otomatis untuk gambar baru dapat dijalankan dengan
`VLM_BASE_URL`, `VLM_MODEL`, dan opsional `VLM_API_KEY` di `.env`.
Pipeline tidak menerbitkan RDF baru jika anotasi belum lengkap.

Setelah data semua anggota masuk, jalankan validasi tanpa `--allow-incomplete`.
Sebelum `entity.ttl` tersedia, mode penuh memang gagal pada 32 target entitas
`depicts` yang belum memiliki kelas; mode parsial menampilkannya sebagai warning.
Untuk uji browser, aplikasi perlu dijalankan di terminal laptop: server dari
lingkungan eksekusi agen tidak dapat dijangkau browser pada sesi pengerjaan ini.
