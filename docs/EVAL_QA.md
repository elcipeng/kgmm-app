# Evaluasi Query CQ, Retrieval GraphRAG, dan Chat QA

PIC Abid · dibuat otomatis oleh `python scripts/eval_qa.py` · data `corpus/qa_gold.json`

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
| Q1 | CQ1 | LFP | 4/5 | 4/5 | 14 | 7 | 1193 ms |
| Q2 | CQ1 | SodiumIon | 2/2 | 2/2 | 14 | 5 | 1505 ms |
| Q3 | CQ2 | Lithium | 1/1 | 1/1 | 14 | 5 | 3333 ms |
| Q4 | CQ2 | - | 1/2 | 1/1 | 14 | 7 | 463 ms |
| Q5 | CQ2 | ElectricCar | 1/1 | 1/1 | 14 | 13 | 1946 ms |
| Q6 | CQ3 | CATL | 2/2 | - | 14 | 1 | 2268 ms |
| Q7 | CQ3 | Nickel | 1/2 | 1/1 | 14 | 8 | 3255 ms |
| Q8 | CQ4 | CATL, Cobalt | 3/3 | - | 14 | 5 | 3810 ms |
| Q9 | CQ4 | LFP, Nickel | 1/3 | 1/2 | 14 | 5 | 4399 ms |
| Q10 | CQ5 | SodiumIon, Lithium | 3/3 | 1/2 | 14 | 1 | 3960 ms |
| Q11 | CQ5 | Nickel | 2/2 | - | 14 | 3 | 3703 ms |
| Q12 | CQ5 | ElectricCar, Indonesia, ElectricVehicle | 2/2 | 1/1 | 14 | 4 | 4057 ms |

- Recall halaman rata-rata: **82%** (23/28)
- Recall aset acuan: **81%** (13/16)
- Sitasi menunjuk aset yang tidak ada di graf: **0**
- Waktu retrieval median: 3333 ms (mode memory, indeks 676 ms sekali muat)

## C. Jawaban ber-sitasi (task 16)

Mode: mode tanpa LLM (ekstraktif). Fakta kunci = potongan jawaban acuan yang muncul di jawaban.

| ID | Fakta kunci | Sitasi dipakai | Sitasi valid |
|---|---|---|---|
| Q1 | 3/5 | 5 | ya |
| Q2 | 2/2 | 5 | ya |
| Q3 | 0/2 | 5 | ya |
| Q4 | 0/5 | 5 | ya |
| Q5 | 0/1 | 5 | ya |
| Q6 | 2/3 | 5 | ya |
| Q7 | 1/1 | 5 | ya |
| Q8 | 1/5 | 5 | ya |
| Q9 | 2/3 | 5 | ya |
| Q10 | 1/3 | 5 | ya |
| Q11 | 1/2 | 5 | ya |
| Q12 | 0/3 | 5 | ya |

Fakta kunci tercakup: **13/35** (37%), 0 pertanyaan gagal dijawab LLM.
