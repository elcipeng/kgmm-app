# data

Satu file per pemilik, jangan edit file milik orang lain.

| File | PIC | Isi | Cara dibuat |
|---|---|---|---|
| `catalog.ttl` | Abid | Metadata korpus (DCAT, Dublin Core) | Disalin dari hasil task 1 |
| `structure.ttl` | Justin | Document, Chapter, Page | `python scripts/extract_text.py` |
| `text.ttl` | Justin | TextChunk, Table, TableRow, rujukan teks ke gambar dan tabel | `python scripts/extract_text.py` |
| `image.ttl` | Belva | 76 Chart, 2 Diagram, caption/deskripsi/label, depicts dan rujukan teks | `python scripts/extract_images.py` |
| `entity.ttl` | Aydin | DomainEntity, mentions, coOccursWith, Assertion | |
| `enrichment.ttl` | Aydin | owl:sameAs, skos:closeMatch, atribut Wikidata | |

`structure.ttl` dan `text.ttl` jangan diedit manual, ubah scriptnya lalu jalankan ulang.

Semua file wajib lolos `python scripts/check_data.py` sebelum PR.
