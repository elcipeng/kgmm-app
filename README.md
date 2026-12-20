# KGMM, Multimodal GraphRAG untuk Rantai Pasok Baterai EV

Proyek Knowledge Graph kelompok AYDBELDAYTIN. Website tanya jawab multimodal yang menjawab pertanyaan dari teks, tabel, dan grafik laporan IEA, lengkap dengan sitasi sampai halaman dan elemen sumbernya.

## Stack

| Bagian | Teknologi |
|---|---|
| Triplestore | Apache Jena Fuseki (Docker) atau rdflib in-memory untuk dev |
| Backend | Python 3.11+, FastAPI |
| Frontend | Next.js 15, React 19, TypeScript |
| Ontologi | OWL, file `ontology/ontology.ttl` |

## Menjalankan

Backend, mode memory (tanpa Docker, cukup untuk dev harian)

```bash
cp .env.example .env
cd backend
python -m venv .venv
.venv\Scripts\activate        # windows
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Cek `http://localhost:8000/api/health`, harus muncul jumlah triple. Dokumentasi API ada di `http://localhost:8000/docs`.

Frontend

```bash
cd frontend
npm install
npm run dev
```

Buka `http://localhost:3000`.

Mode Fuseki (dipakai untuk integrasi dan demo)

```bash
docker compose up -d
python scripts/load_fuseki.py
```

Lalu ubah `STORE_MODE=fuseki` di `.env` dan restart backend. UI Fuseki ada di `http://localhost:3030`.

## Data

Korpus mentah ada di `corpus/` (lihat `corpus/README.md`). PDF tidak di-commit, unduh dulu dengan `powershell -File scripts\download_corpus.ps1` atau salin manual ke `corpus/pdf/`.

```bash
pip install -r scripts/requirements.txt
python scripts/extract_text.py     # task 5, menghasilkan data/structure.ttl dan data/text.ttl
python scripts/extract_images.py   # task 6, render 78 visual + cache anotasi VLM menjadi data/image.ttl
python scripts/extract_entities.py # task 7, menghasilkan data/entity.ttl
python scripts/enrich_wikidata.py  # task 13, menghasilkan data/enrichment.ttl (--offline pakai cache)
python scripts/check_data.py       # validasi semua file di data/
python scripts/validate_shacl.py   # validasi struktur dan relasi gabungan data
python scripts/check_integration.py  # task 9, uji gabung semua file data
python scripts/eval_qa.py          # task 8, 15, 16, hasil di docs/EVAL_QA.md (--llm memanggil Gemini API, memakai kuota)
```

## Struktur dan kepemilikan folder

```
corpus/                   korpus mentah dari task 1    (Abid)
ontology/                 ontologi + query cq          (Justin, ubah lewat kesepakatan)
data/                     satu file .ttl per pemilik   (lihat data/README.md)
scripts/                  cek data, load ke fuseki     (Justin)
backend/app/core/         config, store, format respons (shared, ubah lewat kesepakatan)
backend/app/features/
  sparql/                 Justin
  entity/                 Belva
  search/                 Aydin
  qa/                     Abid
frontend/app/
  sparql/                 Justin
  entity/[id]/            Belva
  search/                 Aydin
  page.tsx (tanya jawab)  Abid
frontend/components/, lib/, layout.tsx, globals.css   shared
```

## Aturan singkat

1. Kerjakan hanya folder milik sendiri. Folder shared dan `ontology/` diubah lewat kesepakatan grup.
2. Semua query ke triplestore lewat `app.core.store` (`select` atau `rows`), jangan bikin koneksi sendiri.
3. Semua endpoint di bawah `/api/{fitur}` dan mengembalikan `{"ok": true, "data": ...}` atau `{"ok": false, "error": ...}`.
4. Frontend memanggil backend lewat `lib/api.ts`.
5. Sebelum PR, jalankan `python scripts/check_data.py` (data) dan `npm run build` (frontend).
6. Satu branch per fitur, merge ke `main` lewat PR yang direview minimal satu anggota lain.
7. Dependency baru diinfokan ke grup dulu.

Aturan lengkap (prefix, pola URI, format API) ada di `CONTRACT.md`.

## Endpoint

| Method | Path | Status |
|---|---|---|
| GET | `/api/health` | Jalan |
| POST | `/api/admin/reload` | Jalan, muat ulang data mode memory |
| POST | `/api/sparql` | Jalan, SELECT dan ASK saja, maksimal 1000 baris |
| GET | `/api/sparql/examples` | Jalan, contoh query dari `backend/app/features/sparql/examples/` dan `ontology/queries/` |
| GET | `/api/search?q=&type=&limit=` | Jalan, cari entitas (label, alias) dan potongan teks, tabel, caption |
| GET | `/api/entity/{id}` | Jalan: atribut, koneksi, bukti teks/visual dan sumber PDF |
| POST | `/api/qa` | Jalan, jawaban ber-sitasi dari subgraf GraphRAG; LLM Gemini, tanpa `GEMINI_API_KEY` memakai kutipan bukti |
| POST | `/api/qa/retrieve` | Jalan, subgraf dan paket bukti saja, tanpa LLM |
| GET | `/api/qa/examples`, `/api/qa/status` | Jalan, contoh pertanyaan dan status LLM |

Entity View dapat dibuka di `/entity`. Panduan menjalankan dan memeriksanya ada di
[`docs/ENTITY_CHECK.md`](docs/ENTITY_CHECK.md). Endpoint bukti gambar berada di
`/api/entity/assets/{path}` dan PDF di `/api/entity/source/{docId}`.

Anotasi 78 visual disimpan di `corpus/visual_annotations.json`; membuat ulang RDF
tidak membutuhkan API key. Untuk visual baru, gunakan `--render-only`, tinjau crop,
lalu anotasi dengan VLM atau endpoint `--vlm-url ... --model ...`. Caption asli
terpisah dari deskripsi AI. Inventaris crop tanpa nomor ada di
`corpus/unnumbered_visuals.csv`. PNG hasil render berada di `assets/figures/`
(diabaikan Git) dan dapat dibuat ulang dari PDF yang cocok checksum manifest.

Saat `data/entity.ttl` belum tersedia, validasi SHACL penuh melaporkan target
`depicts` yang belum memiliki tipe entitas. Untuk pemeriksaan parsial saja:
`python scripts/validate_shacl.py --allow-incomplete`. Opsi ini tetap menolak
struktur aset yang salah dan target yang secara eksplisit memiliki kelas salah.

## Sumber data

IEA (2024), Batteries and Secure Energy Transitions. IEA (2026), Global EV Outlook 2026. IEA (2026), Global Critical Minerals Outlook 2026. Semua berlisensi CC BY 4.0. This is a work derived by AYDBELDAYTIN from IEA material and AYDBELDAYTIN is solely liable and responsible for this derived work. The derived work is not endorsed by the IEA or its Member countries in any manner.
