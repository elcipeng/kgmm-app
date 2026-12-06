# corpus

Data internal mentah proyek (Stream 1), hasil task 1 oleh Abid. Domain rantai pasok baterai kendaraan listrik, tiga laporan IEA berlisensi CC BY 4.0, total 122 halaman terpilih.

| File | Isi |
|---|---|
| `manifest.csv` | Metadata dokumen, rentang halaman terpilih, SHA-256 |
| `numbered_assets.csv` | 54 gambar dan tabel bernomor beserta halamannya |
| `page_inventory.csv` | Caption, rujukan narasi, dan entitas per halaman |
| `entities_seed.csv` | 42 entitas awal dengan QID Wikidata |
| `ATTRIBUTION.md` | Sitasi dan disclaimer wajib |
| `pdf/` | PDF asli, tidak di-commit karena besar |

PDF diunduh dengan `powershell -File scripts\download_corpus.ps1`. Kalau situs IEA menolak unduhan, salin manual ketiga PDF ke `corpus/pdf/` dengan nama `IEA_BSET2024.pdf`, `IEA_GEVO2026.pdf`, dan `IEA_GCMO2026.pdf`.
