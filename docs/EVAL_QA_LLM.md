# Evaluasi Query CQ, Retrieval GraphRAG, dan Chat QA

PIC Abid · dibuat otomatis oleh `python scripts/eval_qa.py --llm` · data `corpus/qa_gold.json`

Jawaban acuan disusun dengan bantuan AI dari teks dan render halaman PDF, dan belum diverifikasi manual. Angka di bawah mengukur sistem terhadap acuan itu, bukan akurasi mutlak. Bobot retrieval disetel sambil melihat pertanyaan yang sama, jadi hasil pada pertanyaan baru bisa lebih rendah.

## A. Query competency question (task 8)

| CQ | Parameter | Diharapkan | Ditemukan | Hasil |
|---|---|---|---|---|
| CQ1 | ent:LFP | BSET2024_FIGURE_1.19, BSET2024_FIGURE_1.22, BSET2024_FIGURE_1.6, GEVO2026_FIGURE_5.4, GEVO2026_FIGURE_5.5 | BSET2024_FIGURE_1.19, BSET2024_FIGURE_1.22, BSET2024_FIGURE_1.6, GEVO2026_FIGURE_5.4, GEVO2026_FIGURE_5.5 | lulus |
| CQ1 | ent:SodiumIon | BSET2024_FIGURE_2.9, GEVO2026_FIGURE_5.8 | BSET2024_FIGURE_2.9, GEVO2026_FIGURE_5.8 | lulus |
| CQ2 | semua dokumen | BSET2024_p64_T1->BSET2024_FIGURE_1.24 | BSET2024_p64_T1->BSET2024_FIGURE_1.24 | lulus |
| CQ2 | rujukan tanpa target | BSET2024_p82_T2:Figure 2.1, GEVO2026_p209_T2:Table 2.1 | BSET2024_p82_T2:Figure 2.1, GEVO2026_p209_T2:Table 2.1 | lulus |
| CQ3 | ent:CATL | CMOC, DRCongo | CMOC, DRCongo | lulus |
| CQ3 | ent:Nickel | Indonesia | Indonesia | lulus |
| CQ4 | ent:CATL | CMOC>DRCongo>DRC_CobaltExportBan>Cobalt | CMOC>DRCongo>DRC_CobaltExportBan>Cobalt | lulus |
| CQ4 | lintas dokumen | BSET2024, GCMO2026 | BSET2024, GCMO2026 | lulus |
| CQ5 | ent:CATL ent:Cobalt | BSET2024 hlm. 64, GCMO2026 hlm. 156, GEVO2026 hlm. 94 | BSET2024 hlm. 64, GCMO2026 hlm. 156, GEVO2026 hlm. 94 | lulus |

Lulus 9 dari 9 pemeriksaan.

## B. Retrieval subgraf GraphRAG (task 15)

Recall halaman = halaman bukti acuan yang muncul di paket bukti (maks. 14 bukti). Recall aset = aset acuan (gambar/tabel) yang ikut terambil.

| ID | CQ | Entitas terdeteksi | Recall halaman | Recall aset | Bukti | Visual | Waktu |
|---|---|---|---|---|---|---|---|
| Q1 | CQ1 | LFP | 4/5 | 4/5 | 14 | 7 | 1644 ms |
| Q2 | CQ1 | SodiumIon | 2/2 | 2/2 | 14 | 5 | 1933 ms |
| Q3 | CQ2 | Lithium | 1/1 | 1/1 | 14 | 5 | 4736 ms |
| Q4 | CQ2 | - | 1/2 | 1/1 | 14 | 7 | 923 ms |
| Q5 | CQ2 | ElectricCar | 1/1 | 1/1 | 14 | 13 | 1123 ms |
| Q6 | CQ3 | CATL | 2/2 | - | 14 | 1 | 1341 ms |
| Q7 | CQ3 | Nickel | 1/2 | 1/1 | 14 | 8 | 1954 ms |
| Q8 | CQ4 | CATL, Cobalt | 3/3 | - | 14 | 5 | 2152 ms |
| Q9 | CQ4 | LFP, Nickel | 1/3 | 1/2 | 14 | 5 | 2194 ms |
| Q10 | CQ5 | SodiumIon, Lithium | 3/3 | 1/2 | 14 | 1 | 2007 ms |
| Q11 | CQ5 | Nickel | 2/2 | - | 14 | 3 | 1416 ms |
| Q12 | CQ5 | ElectricCar, Indonesia, ElectricVehicle | 2/2 | 1/1 | 14 | 4 | 1629 ms |

- Recall halaman rata-rata: **82%** (23/28)
- Recall aset acuan: **81%** (13/16)
- Sitasi menunjuk aset yang tidak ada di graf: **0**
- Waktu retrieval median: 1933 ms (mode memory, indeks 693 ms sekali muat)

## C. Jawaban ber-sitasi (task 16)

Mode: LLM (gemini-3.5-flash-lite). Fakta kunci = potongan jawaban acuan yang muncul di jawaban.

| ID | Fakta kunci | Sitasi dipakai | Sitasi valid |
|---|---|---|---|
| Q1 | 4/5 | 7 | ya |
| Q2 | 2/2 | 2 | ya |
| Q3 | 2/2 | 1 | ya |
| Q4 | 1/5 | 1 | ya |
| Q5 | 1/1 | 1 | ya |
| Q6 | 0/3 | 1 | ya |
| Q7 | 1/1 | 4 | ya |
| Q8 | 3/5 | 4 | ya |
| Q9 | 2/3 | 2 | ya |
| Q10 | 1/3 | 2 | ya |
| Q11 | 1/2 | 2 | ya |
| Q12 | 1/3 | 3 | ya |

Fakta kunci tercakup: **19/35** (54%), 0 pertanyaan gagal dijawab LLM.

### Contoh jawaban

**Q4.** Di Table 2.1, siapa yang menargetkan 100% pada penjualan LDV tepat 2035, dan produsen mobil mana yang menargetkan 100%?

> Berdasarkan Table 2.1 pada dokumen BSET2024, wilayah atau negara yang menargetkan 100% penjualan LDV pada tahun 2035 meliputi Kanada, Uni Eropa, dan Britania Raya. Selain itu, Amerika Serikat juga memiliki target melalui Advanced Clean Cars Rule II untuk mencapai 100% ZEV pada LDV pada 2035, sementara Chile menargetkan 100% penjualan LDV dan kendaraan angkutan umum bebas emisi pada tahun 2035. Untuk produsen mobil, Table 2.1 menyebutkan bahwa produsen mobil dan importir di Kanada diwajibkan memenuhi target tahunan ZEV untuk penjualan LDV sebesar 100% pada tahun 2035, tetapi tidak merinci nama spesifik produsen mobil individual.

**Q8.** CATL berinvestasi di produsen kobalt mana, dan kebijakan apa di negara operasinya yang kemudian memengaruhi harga kobalt?

> CATL berinvestasi di CMOC Group yang merupakan produsen kobalt terbesar kedua di Republik Demokratik Kongo (DRC). Harga kobalt kemudian dipengaruhi oleh kebijakan larangan ekspor sementara yang diumumkan oleh Republik Demokratik Kongo (DRC) pada akhir Februari 2025.

**Q10.** Mengapa harga lithium naik pada awal 2026, dan apa implikasinya bagi sodium-ion?

> Pada awal 2026, harga lithium melonjak tajam karena pengetatan pasokan di hulu yang disebabkan oleh larangan ekspor bijih oleh Zimbabwe. Kenaikan ini membuat harga litium karbonat hampir berlipat ganda dalam waktu singkat menjadi sekitar USD 20.000 per ton setara litium karbonat. Tren kenaikan harga tersebut memperkuat momentum bagi baterai sodium-ion yang tidak bergantung pada lithium dan menawarkan harga yang lebih murah.
