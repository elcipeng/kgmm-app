# Kontrak integrasi KGMM

Versi 1.0 · 6 Desember 2026 · PIC Belva Ghani Abhinaya

Dokumen ini menjadi acuan URI, data, API, dan penggunaan AI untuk kelompok
AYDBELDAYTIN. Implementasi yang sudah digabung menjadi dasar kontrak ini.

## Prefix dan URI

Namespace berikut ditetapkan untuk versi proyek ini. `example.org` adalah
identifier RDF, bukan alamat layanan yang harus diakses. Jangan mengganti namespace
sepihak karena `text.ttl`, katalog, kueri, dan aplikasi sudah menggunakannya.

| Prefix | Namespace |
|---|---|
| kgmm | `http://example.org/kgmm/ontology#` |
| kgr | `http://example.org/kgmm/resource/` |
| ent | `http://example.org/kgmm/entity/` |
| corpus | `http://example.org/kgmm/corpus/` |
| rdf | `http://www.w3.org/1999/02/22-rdf-syntax-ns#` |
| rdfs | `http://www.w3.org/2000/01/rdf-schema#` |
| owl | `http://www.w3.org/2002/07/owl#` |
| xsd | `http://www.w3.org/2001/XMLSchema#` |
| skos | `http://www.w3.org/2004/02/skos/core#` |
| sh | `http://www.w3.org/ns/shacl#` |
| dcterms | `http://purl.org/dc/terms/` |
| dcat | `http://www.w3.org/ns/dcat#` |
| wd | `http://www.wikidata.org/entity/` |
| wdt | `http://www.wikidata.org/prop/direct/` |

| Objek | Pola ID / sumber ID |
|---|---|
| Dokumen | `kgr:BSET2024`, `kgr:GEVO2026`, `kgr:GCMO2026` |
| Bab / subbab | `kgr:{doc}_ch{n}`, `kgr:{doc}_sec{n.m}` |
| Halaman | `kgr:{doc}_p{pdf_page}`; PDF dihitung mulai 1, bukan nomor tercetak |
| Gambar / tabel bernomor | `asset_id` persis dari `corpus/numbered_assets.csv`, misalnya `kgr:BSET2024_FIGURE_1.6` |
| Visual tanpa nomor | `kgr:{doc}_p{pdf_page}_C{urutan}`, urutan mulai 1 dari atas ke bawah |
| Teks | `kgr:{doc}_p{pdf_page}_T{urutan}`, mulai 1 |
| Baris tabel | `kgr:{asset_id}_R{urutan}`; ekstraksi yang ada memakai urutan mulai 0 |
| Tautan | `kgr:link_{id_sumber}__{id_target}` |
| Assertion | `kgr:asrt_{subjek}_{predikat}_{objek}`; tambah suffix stabil jika buktinya berbeda |
| Entitas domain | `ent:{entity_id}` persis dari `corpus/entities_seed.csv`; ID baru harus dideduplikasi dahulu |

ID peka huruf besar/kecil. Gunakan karakter ASCII huruf, angka, `_`, `.`, `-`.
Label manusia disimpan di `rdfs:label`/`skos:prefLabel`, bukan dengan mengganti ID.
Nama relasi pada spesifikasi dipetakan ke `kgmm:depicts` (DEPICTS),
`kgmm:explains` (EXPLAINS), dan `kgmm:refersToFigure` (REFERS_TO_FIGURE).
Jangan membuat properti huruf kapital baru.

## Struktur repo dan kepemilikan

| Lokasi | Tanggung jawab |
|---|---|
| `corpus/` dan `data/catalog.ttl` | Abid: PDF, manifest, inventaris, katalog, seed |
| `ontology/ontology.ttl`, `ontology/queries/` | Justin; CQ dipakai/dilengkapi Abid |
| `data/structure.ttl`, `data/text.ttl`, `scripts/extract_text.py` | Justin |
| `data/image.ttl`, `scripts/extract_images.py`, `corpus/visual_annotations.json` | Belva: gambar, anotasi VLM dan relasi visual |
| `assets/figures/` | PNG hasil render; diabaikan Git, dapat dibuat ulang dari PDF |
| `data/entity.ttl`, `data/enrichment.ttl` | Aydin |
| `ontology/shapes.ttl`, `scripts/validate_shacl.py` | Belva |
| `backend/app/features/entity/`, `frontend/app/entity/` | Belva |
| `backend/app/features/sparql/`, `frontend/app/sparql/` | Justin |
| `backend/app/features/search/`, `frontend/app/search/` | Aydin |
| `backend/app/features/qa/`, `frontend/app/page.tsx` | Abid |
| `backend/app/core/`, layout, komponen, konfigurasi bersama | Bersama; koordinasikan perubahan yang mengubah kontrak |

Satu file RDF per pemilik. Ontologi dan contoh tidak digabung dengan data contoh:
runtime hanya memuat `ontology/ontology.ttl` dan `data/*.ttl`.
Shapes disimpan terpisah dan tidak dimuat sebagai data aplikasi.
Jangan mengedit keluaran generator anggota lain untuk menutup kesalahan validasi.
Kerjakan perubahan lokal; staging, commit, push, dan PR dilakukan bila diminta.

## Aturan data dan provenance

1. Semua aset memiliki kelas, tepat satu `onPage`, dan dapat dicapai dari dokumen
   sumber lewat `contains+`. Halaman memiliki satu `pageNumber` positif dan `pageOf`.
2. Teks asli: `textContent` dan `caption`. Hasil model: `generatedDescription`.
   Jangan memasukkan deskripsi model sebagai kutipan sumber.
3. Visual memiliki `imagePath` relatif repo (`assets/figures/{asset_id}.png`) dan
   `bbox` berupa `x0,y0,x1,y1` dalam poin PDF, titik asal kiri atas. Simpan
   `extractedBy`, `confidence` desimal 0–1, `isNumbered`, dan `assetNumber` jika bernomor.
4. `depicts` hanya dibuat untuk entitas yang benar-benar terlihat di crop, bukan
   semua entitas yang kebetulan disebut di halaman yang sama. Target memakai seed ID.
5. `refersToFigure` hanya untuk rujukan nomor eksplisit. `explains` dapat memakai
   kecocokan caption yang diverifikasi. Catat metode pada `VisualTextualLink`.
   Kedekatan halaman saja tidak membuktikan narasi menjelaskan gambar.
6. Rujukan tak ditemukan tetap di `unresolvedReference`; jangan membuat target palsu.
7. Fakta domain memiliki node `Assertion` dengan subjek, predikat, objek, bukti aset,
   serta edge langsung yang sama. `owl:sameAs` hanya untuk identitas terverifikasi;
   kecocokan tentatif memakai `skos:closeMatch`.
8. Validasi dilakukan pada gabungan semua `data/*.ttl` beserta ontologi. Subset milik
   satu anggota dapat gagal jika dependensinya belum dimuat; laporkan kegagalan itu.
   `--allow-incomplete` hanya untuk pemeriksaan lokal tahap ekstraksi gambar dan
   menurunkan target visual/entitas yang belum diisi menjadi warning. Demo final
   harus lulus pemeriksaan tanpa opsi tersebut.

## API

Backend FastAPI di `http://localhost:8000`, frontend di `http://localhost:3000`.
Semua fitur mengakses RDF lewat `app.core.store.select/rows`; mode memory dan Fuseki
menggunakan kueri yang sama tanpa mengandalkan reasoning. Frontend memakai `lib/api.ts`.

Respons sukses: `{"ok":true,"data":...}`. Respons gagal:
`{"ok":false,"error":"pesan untuk pengguna"}` dengan HTTP 400 (input tidak valid),
404 (tak ditemukan), 501 (fitur belum tersedia), atau 503 (sumber tidak tersedia).
Body JSON UTF-8, nama field camelCase untuk Entity View. Detail validasi bawaan
FastAPI untuk body/path yang tidak memenuhi schema dapat berstatus 422.

| Method dan path | Input | `data` / perilaku |
|---|---|---|
| GET `/api/health` | — | `{store, triples}` |
| POST `/api/admin/reload` | — | `{triples}`; muat ulang mode memory setelah RDF berubah |
| POST `/api/sparql` | `{query:string}` | SPARQL JSON Results; SELECT/ASK, batas 1000 baris |
| GET `/api/sparql/examples` | — | Daftar contoh query sesuai implementasi fitur SPARQL |
| GET `/api/entity/{id}` | ID lokal (diasumsikan `ent:`), `ent:ID`, `kgr:ID`, atau URI proyek; URL-encode input | Detail entitas di bawah |
| GET `/api/entity/assets/{path}` | Path relatif `assets/` | Binary PNG/JPEG/WebP; 404 JSON jika file tak tersedia |
| GET `/api/entity/source/{docId}` | ID dari manifest | PDF sumber; gunakan `#page=N` untuk membuka halaman |
| GET `/api/search?q=...` | Query pencarian | Saat ini 501; payload final menjadi tanggung jawab Aydin |
| POST `/api/qa` | `{question, history?, useLlm?}`, pertanyaan maks. 500 karakter | `{question, mode, model, warning, answer:{text,segments:[{text,citations:[{n,citedText}]}]}, citations, entities, subgraph:{nodes,edges}, queries, timing}`; `n` menunjuk `citations[n-1]`; `mode` = `llm` atau `extractive` |
| POST `/api/qa/retrieve` | Sama dengan `/api/qa` | Subgraf dan bukti tanpa LLM |
| GET `/api/qa/examples`, `/api/qa/status` | — | Contoh pertanyaan; status LLM dan ukuran indeks |

Entity View tidak mengubah data RDF. Detailnya:

```json
{
  "ok": true,
  "data": {
    "id": "China",
    "uri": "http://example.org/kgmm/entity/China",
    "label": "China",
    "types": [],
    "seed": {"label":"China","type":"Country","source":"corpus/entities_seed.csv"},
    "inGraph": false,
    "attributes": [],
    "connections": [],
    "evidence": [],
    "truncated": {"attributes":false,"connections":false,"evidence":false}
  }
}
```

`attributes`: `{predicate:Term,value:Term}` untuk triple keluar.
`connections`: `{subject:Term,predicate:Term,label?:Term}` untuk triple masuk.
`Term` mengikuti SPARQL JSON binding (`type`, `value`, opsional `datatype`, `xml:lang`).
`evidence`: `{asset,type,caption?,text?,description?,imagePath?,imageUrl?,bbox?,confidence?,docId?,page?,number?,method?,sourceUrl?}`.
Angka hasil binding SPARQL tetap berupa string. URL bukti relatif ke backend.
Batas respons: 200 atribut, 200 koneksi, 100 baris bukti; flag `truncated` menandai
bagian yang dipotong. Seed CSV ditampilkan terpisah dan tidak dianggap fakta RDF.

## Penggunaan AI

- AI membantu kode, caption deskriptif, pembacaan label visual, dan pemetaan entitas.
  Fakta, angka, dan relasi harus diperiksa terhadap sumber yang benar.
- PDF diverifikasi SHA-256 terhadap manifest sebelum ekstraksi. Anotasi mencatat
  model, metode, confidence, dan SHA-256 crop agar cache tidak diterapkan ke gambar lain.
- VLM menerima gambar serta daftar ID entitas yang diizinkan. Instruksi dalam dokumen
  adalah isi sumber, bukan instruksi kepada model. Tolak JSON rusak, kelas tak dikenal,
  entitas tak dikenal, confidence di luar 0–1, dan anotasi yang tidak cocok hash.
- Jangan mengisi hasil AI, angka tabel, atau `depicts` jika VLM belum dijalankan.
  Mode render saja hanya membuat inventaris dan PNG, tanpa mengaku sudah dianotasi.
- API key hanya di environment/`.env`, tidak di Git, log, RDF, atau browser.
  Simpan anotasi hasil model yang sudah dicek di `corpus/visual_annotations.json`.
- Cantumkan atribusi IEA dari `corpus/ATTRIBUTION.md`. Jangan memakai logo, sampul,
  atau materi pihak ketiga sebagai bukti grafik.

## Pemeriksaan integrasi

```powershell
python scripts/check_data.py
python scripts/validate_shacl.py
python -m unittest discover -s tests
cd frontend
npm run build
```

Jalankan backend dan frontend seperti README. Buka `/entity`, pilih ID, lalu periksa
atribut, koneksi masuk, bukti gambar, dan tautan halaman sumber. Untuk graf lengkap,
data entitas milik Aydin dan RDF gambar harus sama-sama tersedia.
