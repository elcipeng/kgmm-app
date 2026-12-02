# data

Satu file per pemilik, jangan edit file milik orang lain.

| File | PIC | Isi |
|---|---|---|
| `structure.ttl` | Justin | Document, Chapter, Page |
| `text.ttl` | Justin | TextChunk, Table, TableRow, rujukan teks |
| `image.ttl` | Belva | Chart, Diagram, Image, depicts |
| `entity.ttl` | Aydin | DomainEntity, mentions, coOccursWith, Assertion |
| `enrichment.ttl` | Aydin | owl:sameAs, skos:closeMatch, atribut Wikidata |
| `sample.ttl` | Justin | Contoh kecil untuk tes, dihapus kalau data asli sudah lengkap |

Semua file wajib lolos `python scripts/check_data.py` sebelum PR.
