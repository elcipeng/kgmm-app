# Task 2: Ontologi Multimodal

Kelompok AYDBELDAYTIN · PIC Justin · 01/12/2026 · Status draft v0.1, menunggu review kelompok

## Isi folder

| File | Isi |
|---|---|
| `ontology.ttl` | Ontologi OWL (class, property, aturan reasoning) |
| `sample_data.ttl` | Contoh data kecil untuk menguji ontologi, bukan data final dan tidak di-load ke triplestore |
| `queries/` | Query SPARQL CQ1 sampai CQ5 dan cek rujukan tanpa target |
| `cek_ontologi.py` | Parse, reasoning OWL RL, jalankan semua query, cek pelanggaran disjoint |

Cara cek, jalankan `pip install rdflib owlrl` lalu `python ontology/cek_ontologi.py` dari root repo.

## Gambaran besar

Ontologi dibagi jadi empat lapis yang mengikuti deskripsi Topik 4.

| Lapis | Class utama | Fungsi |
|---|---|---|
| Struktur dokumen | `Document`, `Chapter`, `Subsection`, `Page` | Hierarki dokumen dan lokasi untuk sitasi |
| Aset multimodal | `TextChunk`, `Table`, `TableRow`, `Chart`, `Diagram`, `Image` | Unit konten yang bisa disitasi |
| Tautan lintas modalitas | `VisualTextualLink`, `LinkMethod` | Mencatat teks mana merujuk visual mana dan bagaimana tautannya ditemukan |
| Entitas domain | `Company`, `Country`, `Region`, `Mineral`, `BatteryChemistry`, `BatteryTechnology`, `VehicleType`, `Process`, `Policy` | Hal dunia nyata yang dibahas, ditautkan ke Wikidata |

Ditambah `Assertion` untuk menyimpan fakta antar entitas beserta buktinya.

## Relasi wajib dari topik

| Di dokumen topik | Di ontologi | Dari ke |
|---|---|---|
| CONTAINS | `kgmm:contains` (transitif, inverse `isContainedIn`) | Document atau Section ke Section atau aset |
| DEPICTS | `kgmm:depicts` | VisualAsset ke DomainEntity |
| EXPLAINS | `kgmm:explains` (inverse `isExplainedBy`) | TextChunk ke Table atau VisualAsset |
| REFERS_TO_FIGURE | `kgmm:refersToFigure` | TextChunk ke VisualAsset |
| REFERS_TO_TABLE | `kgmm:refersToTable` | TextChunk ke Table |
| CO_OCCURS_WITH | `kgmm:coOccursWith` (simetris) | DomainEntity ke DomainEntity |

Entitas yang disebut di teks pakai `kgmm:mentions`. `mentions` dan `depicts` sama sama turunan `kgmm:hasEntity`, jadi query bisa pilih mau teks saja, visual saja, atau keduanya.

## Keputusan desain dan alasannya

**Page jadi class sendiri, bukan cuma angka.** Setiap aset menunjuk halamannya lewat `onPage`, dan halaman menunjuk dokumennya lewat `pageOf`. Sitasi di UI selalu butuh dokumen dan halaman, jadi dua hop ini selalu ada. Nomor yang disimpan adalah nomor halaman PDF sesuai catatan Abid.

**Chart, Diagram, dan Image dipisah.** Hampir semua visual di korpus berupa grafik data. Pemisahan ini membantu VLM memilih prompt yang tepat dan membantu filter di UI.

**Aset tanpa nomor tetap didukung.** Grafik GCMO2026 tidak punya nomor, jadi `assetNumber` boleh kosong dan `isNumbered` bernilai false. Tautannya ke teks memakai metode `CaptionMatch` atau `LayoutProximity`.

**Rujukan eksplisit dan implisit dibedakan.** Edge langsung `refersToFigure` hanya untuk rujukan eksplisit. Setiap tautan juga boleh dicatat sebagai node `VisualTextualLink` berisi sumber, target, metode, dan confidence. Dengan begitu jawaban chatbot bisa membedakan bukti kuat dan bukti lemah.

**Rujukan tanpa target dicatat, bukan ditebak.** Kasus seperti Table 2.1 di GEVO2026 hlm. 209 disimpan di `unresolvedReference` dan bisa dicek dengan `queries/cek_unresolved.rq`.

**Caption asli dan hasil VLM dipisah.** `caption` hanya berisi teks dari dokumen, sedangkan `generatedDescription` berisi hasil VLM. Ini penting supaya sitasi tidak mencampur teks sumber dengan teks buatan model.

**Fakta antar entitas punya bukti.** Edge seperti `CATL investsIn CMOC` ditulis langsung supaya query multi-hop sederhana. Node `Assertion` menyimpan aset yang menjadi buktinya, sehingga jawaban multi-hop tetap bisa disitasi sampai halaman.

**Tautan ke Wikidata pakai `owl:sameAs`** hanya untuk identitas yang benar benar sama. Kecocokan longgar pakai `skos:closeMatch`, sesuai saran Abid.

## Fitur OWL yang dipakai

| Fitur | Contoh | Hasil reasoning |
|---|---|---|
| TransitiveProperty | `contains` | Document otomatis contains aset di dalam bab |
| SymmetricProperty | `coOccursWith` | Cukup tulis satu arah |
| inverseOf | `explains` dan `isExplainedBy` | Arah sebaliknya otomatis ada |
| propertyChainAxiom | `fromDocument` = `onPage` lalu `pageOf` | Aset tahu dokumen asalnya |
| propertyChainAxiom | `containsEntity` = `contains` lalu `hasEntity` | Dokumen tahu entitas apa saja di dalamnya |
| AllDisjointClasses | TextChunk, Table, VisualAsset | Satu aset tidak boleh punya dua jenis |
| FunctionalProperty | `onPage`, `pageNumber` | Satu aset satu halaman |
| oneOf | `LinkMethod`, `ExtractionMethod` | Nilai metode terbatas dan seragam |

Bagian ini bisa jadi bahan slide untuk menunjukkan pemakaian materi OWL.

## Usulan aturan URI untuk CONTRACT.md

Namespace masih placeholder `example.org` dan baru final setelah CONTRACT.md disepakati. Pola ID mengikuti `numbered_assets.csv` dan `entities_seed.csv` supaya data semua orang langsung nyambung.

| Prefix | Namespace | Untuk |
|---|---|---|
| `kgmm:` | `http://example.org/kgmm/ontology#` | Class dan property |
| `kgr:` | `http://example.org/kgmm/resource/` | Dokumen, halaman, aset, link, assertion |
| `ent:` | `http://example.org/kgmm/entity/` | Entitas domain |
| `corpus:` | `http://example.org/kgmm/corpus/` | Katalog dari Abid (`catalog.ttl`) |

| Jenis | Pola ID | Contoh |
|---|---|---|
| Dokumen | `kgr:{doc}` | `kgr:BSET2024` |
| Bab atau subbab | `kgr:{doc}_ch{n}`, `kgr:{doc}_sec{n.m}` | `kgr:BSET2024_ch1` |
| Halaman | `kgr:{doc}_p{halaman}` | `kgr:BSET2024_p27` |
| Gambar atau tabel bernomor | `kgr:{doc}_FIGURE_{n}`, `kgr:{doc}_TABLE_{n}` | `kgr:BSET2024_FIGURE_1.6` |
| Grafik tanpa nomor | `kgr:{doc}_p{halaman}_C{urutan}` | `kgr:GCMO2026_p140_C1` |
| Potongan teks | `kgr:{doc}_p{halaman}_T{urutan}` | `kgr:BSET2024_p26_T1` |
| Baris tabel | `kgr:{idTabel}_R{urutan}` | `kgr:BSET2024_TABLE_2.1_R3` |
| Tautan | `kgr:link_{idSumber}__{idTarget}` | `kgr:link_BSET2024_p26_T1__FIGURE_1.6` |
| Assertion | `kgr:asrt_{subjek}_{predikat}_{objek}` | `kgr:asrt_CATL_investsIn_CMOC` |
| Entitas | `ent:{entity_id}` dari `entities_seed.csv` | `ent:CATL`, `ent:DRCongo` |

## Yang wajib diisi tiap orang

| PIC | Task | Class dan property yang diisi |
|---|---|---|
| Justin | 5, teks dan tabel | `Document`, `Chapter`, `Page`, `TextChunk`, `Table`, `TableRow`, `textContent`, `refersToTable`, `refersToFigure`, `explains`, `unresolvedReference` |
| Belva | 6, gambar | `Chart`, `Diagram`, `Image`, `caption`, `generatedDescription`, `legendLabel`, `bbox`, `imagePath`, `depicts` |
| Aydin | 7 dan 13, entitas | Semua subclass `DomainEntity`, `mentions`, `coOccursWith`, `owl:sameAs` atau `skos:closeMatch`, relasi domain, `Assertion` |
| Abid | 8, 15, 16 | Pakai `queries/` sebagai titik awal, data `Assertion` dan `onPage` untuk citation |

Setiap aset minimal punya jenis class, `onPage`, dan harus bisa dicapai dari Document lewat `contains`, langsung atau lewat bab. Aturan ini nanti bisa dijadikan shape SHACL oleh Belva.

## Hasil uji dengan sample data

Semua query CQ1 sampai CQ5 mengembalikan hasil yang diharapkan, baik tanpa reasoning maupun dengan reasoning OWL RL, dan tidak ada pelanggaran disjoint. Query ditulis dengan property path seperti `kgmm:mentions|kgmm:depicts` dan `kgmm:onPage/kgmm:pageOf` supaya tetap jalan di triplestore yang reasoning-nya mati.

Contoh CQ4 menemukan jalur CATL ke CMOC ke DRC ke kebijakan larangan ekspor ke cobalt, dengan bukti dari BSET2024 dan GCMO2026.

## Pertanyaan terbuka untuk kelompok

1. Namespace final dan nama prefix, diputuskan di CONTRACT.md.
2. Satuan TextChunk, per paragraf atau per jumlah token. Usulan per paragraf.
3. Isi tabel titik warna (BSET Table 1.2, 1.4, 1.5) diisi manual atau lewat VLM.
4. Relasi domain sekarang baru sembilan. Tambahan relasi sebaiknya diusulkan Aydin setelah lihat hasil ekstraksi entitas, lalu disepakati dulu sebelum dipakai.
5. Bab dan subbab diekstrak semua atau cukup halaman. Usulan minimal bab supaya `contains` punya hierarki.
