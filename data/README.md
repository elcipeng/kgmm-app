# data

Satu file per pemilik, jangan edit file milik orang lain.

| File | PIC | Isi | Cara dibuat |
|---|---|---|---|
| `catalog.ttl` | Abid | Metadata korpus (DCAT, Dublin Core) | Disalin dari hasil task 1 |
| `structure.ttl` | Justin | Document, Chapter, Page | `python scripts/extract_text.py` |
| `text.ttl` | Justin | TextChunk, Table, TableRow, rujukan teks ke gambar dan tabel | `python scripts/extract_text.py` |
| `image.ttl` | Belva | 76 Chart, 2 Diagram, caption/deskripsi/label, depicts dan rujukan teks | `python scripts/extract_images.py` |
| `entity.ttl` | Aydin | DomainEntity, mentions, coOccursWith, relasi domain, Assertion | `python scripts/extract_entities.py` |
| `enrichment.ttl` | Aydin | owl:sameAs, skos:closeMatch, atribut Wikidata | `python scripts/enrich_wikidata.py` (atau `--offline` dari cache) |

`structure.ttl`, `text.ttl`, `entity.ttl`, dan `enrichment.ttl` jangan diedit manual, ubah script atau aturannya lalu jalankan ulang.

`entity.ttl` membaca file data anggota lain (teks, tabel, caption dan `depicts` dari `image.ttl`), jadi jalankan ulang `extract_entities.py` setiap kali `text.ttl` atau `image.ttl` berubah.

Semua file wajib lolos `python scripts/check_data.py` sebelum PR.
