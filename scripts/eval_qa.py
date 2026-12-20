"""evaluasi task 8, 15, 16 (pic abid), hasil ditulis ke docs/EVAL_QA.md

bagian a, query cq berparameter di ontology/queries/cqp*.rq dibandingkan jawaban acuan
bagian b, retrieval graphrag untuk 12 pertanyaan acuan: recall halaman dan aset, validitas sitasi
bagian c (opsional, --llm), jawaban gemini ber-sitasi dan kecocokan fakta kunci, memakai kuota api.

jalankan dari root repo: python scripts/eval_qa.py [--llm]
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core import store  # noqa: E402
from app.features.qa import extractive, llm  # noqa: E402
from app.features.qa.retrieval import KGR, get_index, local, retrieve  # noqa: E402

GOLD = json.loads((ROOT / "corpus/qa_gold.json").read_text(encoding="utf-8"))["questions"]
QUERY_DIR = ROOT / "ontology/queries"


def run_cq(name: str, values: str | None = None) -> list[dict]:
    q = (QUERY_DIR / name).read_text(encoding="utf-8")
    if values is not None:
        q = re.sub(r"VALUES \?(e|perusahaan) \{[^}]*\}", lambda m: f"VALUES ?{m.group(1)} {{ {values} }}", q, count=1)
    data = store.select(q, with_prefixes=False)
    return [{k: v["value"] for k, v in b.items()} for b in data["results"]["bindings"]]


def part_a() -> tuple[list[str], int, int]:
    lines = ["## A. Query competency question (task 8)", "",
             "| CQ | Parameter | Diharapkan | Ditemukan | Hasil |", "|---|---|---|---|---|"]
    passed = total = 0

    def check(cq, param, expected: set[str], found: set[str]):
        nonlocal passed, total
        hit = expected & found
        total += 1
        ok = hit == expected
        passed += ok
        lines.append(f"| {cq} | {param} | {', '.join(sorted(expected))} | {', '.join(sorted(hit)) or '-'} "
                     f"| {'lulus' if ok else f'{len(hit)}/{len(expected)}'} |")

    rows = run_cq("cqp1_visual_entitas.rq", "ent:LFP")
    check("CQ1", "ent:LFP", {"BSET2024_FIGURE_1.6", "BSET2024_FIGURE_1.19", "BSET2024_FIGURE_1.22",
                             "GEVO2026_FIGURE_5.4", "GEVO2026_FIGURE_5.5"}, {local(r["asset"]) for r in rows})
    rows = run_cq("cqp1_visual_entitas.rq", "ent:SodiumIon")
    check("CQ1", "ent:SodiumIon", {"GEVO2026_FIGURE_5.8", "BSET2024_FIGURE_2.9"}, {local(r["asset"]) for r in rows})
    rows = run_cq("cqp2_teks_visual_tabel.rq")
    found = {f"{local(r['teks'])}->{local(r['target'])}" for r in rows if r.get("target")}
    check("CQ2", "semua dokumen", {"BSET2024_p64_T1->BSET2024_FIGURE_1.24"}, found)
    unresolved = {f"{local(r['teks'])}:{r['rujukanTakDitemukan']}" for r in rows if r.get("rujukanTakDitemukan")}
    check("CQ2", "rujukan tanpa target", {"GEVO2026_p209_T2:Table 2.1", "BSET2024_p82_T2:Figure 2.1"}, unresolved)
    rows = run_cq("cqp3_kookurensi_modalitas.rq", "ent:CATL")
    check("CQ3", "ent:CATL", {"CMOC", "DRCongo"}, {local(r["lain"]) for r in rows})
    rows = run_cq("cqp3_kookurensi_modalitas.rq", "ent:Nickel")
    check("CQ3", "ent:Nickel", {"Indonesia"}, {local(r["lain"]) for r in rows})
    rows = run_cq("cqp4_multihop_kebijakan.rq", "ent:CATL")
    path = {f"{local(r['target'])}>{local(r['negara'])}>{local(r['kebijakan'])}>{local(r['mineral'])}" for r in rows}
    check("CQ4", "ent:CATL", {"CMOC>DRCongo>DRC_CobaltExportBan>Cobalt"}, path)
    docs = {r["bukti3"].split(" ")[0] for r in rows} | {r["bukti1"].split(" ")[0] for r in rows}
    check("CQ4", "lintas dokumen", {"BSET2024", "GCMO2026"}, docs)
    rows = run_cq("cqp5_subgraf_konteks.rq", "ent:CATL ent:Cobalt")
    pages = {(r["doc"], int(r["page"])) for r in rows}
    check("CQ5", "ent:CATL ent:Cobalt", {"BSET2024 hlm. 64", "GCMO2026 hlm. 156", "GEVO2026 hlm. 94"},
          {f"{d} hlm. {p}" for d, p in pages})
    lines += ["", f"Lulus {passed} dari {total} pemeriksaan.", ""]
    return lines, passed, total


def asset_exists(aid: str) -> bool:
    return bool(store.select(f"ASK {{ <{KGR}{aid}> ?p ?o }}")["boolean"])


def part_b():
    index = get_index()
    lines = ["## B. Retrieval subgraf GraphRAG (task 15)", "",
             "Recall halaman = halaman bukti acuan yang muncul di paket bukti (maks. 14 bukti). "
             "Recall aset = aset acuan (gambar/tabel) yang ikut terambil.", "",
             "| ID | CQ | Entitas terdeteksi | Recall halaman | Recall aset | Bukti | Visual | Waktu |",
             "|---|---|---|---|---|---|---|---|"]
    stats = {"page_hit": 0, "page_total": 0, "asset_hit": 0, "asset_total": 0, "invalid": 0, "ms": []}
    results = {}
    for g in GOLD:
        t0 = time.perf_counter()
        r = retrieve(g["question"])
        ms = round((time.perf_counter() - t0) * 1000)
        stats["ms"].append(ms)
        results[g["id"]] = r
        pages = {(ev.doc, ev.page) for ev in r.evidence if ev.doc}
        ids = {ev.id for ev in r.evidence}
        for ev in r.evidence:
            if ev.asset and ev.asset.table:
                ids.add(ev.asset.table)
            if ev.asset and not asset_exists(ev.asset.id):
                stats["invalid"] += 1
        gp = {(d, p) for d, p in g["pages"]}
        ph, ah = len(gp & pages), len(set(g["assets"]) & ids)
        stats["page_hit"] += ph
        stats["page_total"] += len(gp)
        stats["asset_hit"] += ah
        stats["asset_total"] += len(g["assets"])
        visual = sum(ev.kind in ("Chart", "Diagram", "Image") for ev in r.evidence)
        ar = f"{ah}/{len(g['assets'])}" if g["assets"] else "-"
        lines.append(f"| {g['id']} | {g['cq']} | {', '.join(l.id for l in r.links) or '-'} | {ph}/{len(gp)} | {ar} "
                     f"| {len(r.evidence)} | {visual} | {ms} ms |")
    pr = stats["page_hit"] / stats["page_total"]
    ar = stats["asset_hit"] / stats["asset_total"]
    lines += ["", f"- Recall halaman rata-rata: **{pr:.0%}** ({stats['page_hit']}/{stats['page_total']})",
              f"- Recall aset acuan: **{ar:.0%}** ({stats['asset_hit']}/{stats['asset_total']})",
              f"- Sitasi menunjuk aset yang tidak ada di graf: **{stats['invalid']}**",
              f"- Waktu retrieval median: {sorted(stats['ms'])[len(stats['ms']) // 2]} ms "
              f"(mode memory, indeks {index.load_ms} ms sekali muat)", ""]
    return lines, results, stats


def fact_hits(text: str, facts: list[str]) -> int:
    return sum(bool(re.search(f, text, re.I)) for f in facts)


def ask_llm(g, r):
    try:
        return llm.ask(g["question"], r.evidence).segments
    except llm.LlmUnavailable as exc:
        return exc


def part_c(results, use_llm: bool):
    title = "## C. Jawaban ber-sitasi (task 16)"
    mode = f"LLM ({llm.MODEL})" if use_llm else "mode tanpa LLM (ekstraktif)"
    lines = [title, "", f"Mode: {mode}. Fakta kunci = potongan jawaban acuan yang muncul di jawaban.", "",
             "| ID | Fakta kunci | Sitasi dipakai | Sitasi valid |", "|---|---|---|---|"]
    tot_hit = tot = failed = 0
    answers = {}
    if use_llm:
        with ThreadPoolExecutor(3) as pool:
            replies = dict(zip([g["id"] for g in GOLD], pool.map(lambda g: ask_llm(g, results[g["id"]]), GOLD)))
    for g in GOLD:
        r = results[g["id"]]
        if use_llm:
            segments = replies[g["id"]]
            if isinstance(segments, llm.LlmUnavailable):
                print(f"[WARN] {g['id']}: {segments}")
                lines.append(f"| {g['id']} | gagal: {segments} | - | - |")
                failed += 1
                answers[g["id"]] = "(LLM gagal)"
                continue
        else:
            segments = extractive.answer(g["question"], r.evidence)
        text = "".join(s["text"] for s in segments)
        cited = {c["n"] for s in segments for c in s["citations"]}
        valid = all(1 <= n <= len(r.evidence) for n in cited)
        hits = fact_hits(text, g["keyFacts"])
        tot_hit += hits
        tot += len(g["keyFacts"])
        answers[g["id"]] = text
        lines.append(f"| {g['id']} | {hits}/{len(g['keyFacts'])} | {len(cited)} | {'ya' if valid else 'tidak'} |")
    lines += ["", f"Fakta kunci tercakup: **{tot_hit}/{tot}** ({tot_hit / max(tot, 1):.0%}), {failed} pertanyaan gagal dijawab LLM.", ""]
    if use_llm:
        lines += ["### Contoh jawaban", ""]
        for gid in ("Q4", "Q8", "Q10"):
            lines += [f"**{gid}.** {next(g['question'] for g in GOLD if g['id'] == gid)}", "",
                      "> " + answers[gid].strip().replace("\n", "\n> "), ""]
    return lines


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--llm", action="store_true", help="panggil Gemini API, memakai kuota")
    ap.add_argument("--out", type=Path, default=ROOT / "docs/EVAL_QA.md")
    args = ap.parse_args()
    if args.llm and not llm.credentials_available():
        sys.exit("GEMINI_API_KEY belum diatur di .env")

    a, ap_pass, ap_total = part_a()
    b, results, stats = part_b()
    c = part_c(results, args.llm)
    head = ["# Evaluasi Query CQ, Retrieval GraphRAG, dan Chat QA", "",
            "PIC Abid · dibuat otomatis oleh `python scripts/eval_qa.py"
            + (" --llm" if args.llm else "") + "` · data `corpus/qa_gold.json`", "",
            "Jawaban acuan disusun dengan bantuan AI dari teks dan render halaman PDF, dan belum diverifikasi manual. "
            "Angka di bawah mengukur sistem terhadap acuan itu, bukan akurasi mutlak. "
            "Bobot retrieval disetel sambil melihat pertanyaan yang sama, jadi hasil pada pertanyaan baru bisa lebih rendah.", ""]
    args.out.write_text("\n".join(head + a + b + c), encoding="utf-8")
    print(f"[OK] CQ {ap_pass}/{ap_total}, recall halaman {stats['page_hit']}/{stats['page_total']}, "
          f"sitasi invalid {stats['invalid']} -> {args.out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
