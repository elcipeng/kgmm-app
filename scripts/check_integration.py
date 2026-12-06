# uji coba penggabungan seluruh file rdf
#
# memuat ontologi dan semua data/*.ttl jadi satu graf, lalu memeriksa konsistensi lintas file:
# uri yang dirujuk tapi tidak didefinisikan, kelas bentrok antar file, target relasi yang salah jenis,
# entitas di luar seed, aset tanpa halaman, dan jumlah hasil setiap query cq.
# hasilnya laporan, exit code 1 hanya kalau ada masalah berstatus GAGAL (atau semua masalah dengan --strict)
import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path

from rdflib import Graph, Namespace, RDF, RDFS, URIRef

ROOT = Path(__file__).resolve().parents[1]
KGMM = Namespace("http://example.org/kgmm/ontology#")
BASE = "http://example.org/kgmm/"
ENT = BASE + "entity/"

ASSET_CLASSES = ("TextChunk", "Table", "Chart", "Diagram", "Image")
VISUAL_CLASSES = ("Chart", "Diagram", "Image")


def short(uri) -> str:
    s = str(uri)
    for p, ns in (("kgmm:", str(KGMM)), ("kgr:", BASE + "resource/"), ("ent:", ENT)):
        if s.startswith(ns):
            return p + s[len(ns):]
    return s


class Report:
    def __init__(self):
        self.items = []  # (status, judul, detail list)

    def add(self, status, title, details=()):
        self.items.append((status, title, list(details)))

    def print(self, limit=8):
        for status, title, details in self.items:
            print(f"[{status}] {title}")
            for d in details[:limit]:
                print(f"    - {d}")
            if len(details) > limit:
                print(f"    ... dan {len(details) - limit} lagi")

    def failed(self, strict):
        bad = {"GAGAL", "PERINGATAN"} if strict else {"GAGAL"}
        return any(s in bad for s, _, _ in self.items)


def load(data_dir: Path):
    onto = Graph().parse(ROOT / "ontology" / "ontology.ttl")
    merged = Graph()
    merged += onto
    per_file = {}
    for f in sorted(data_dir.glob("*.ttl")):
        g = Graph().parse(f)
        per_file[f.name] = g
        merged += g
    return onto, merged, per_file


def classes_of(g, node):
    return {o for o in g.objects(node, RDF.type) if str(o).startswith(str(KGMM))}


def is_a(onto, g, node, cls) -> bool:
    for c in classes_of(g, node):
        if cls in set(onto.transitive_objects(c, RDFS.subClassOf)):
            return True
    return False


def run(data_dir: Path) -> Report:
    rep = Report()
    onto, g, per_file = load(data_dir)
    rep.add("INFO", f"{len(per_file)} file data digabung, total {len(g)} triple termasuk ontologi",
            [f"{n}: {len(fg)} triple" for n, fg in per_file.items()])

    # 1. kelas yang bentrok antar file, satu node diberi kelas berbeda di file berbeda
    typed_in = defaultdict(lambda: defaultdict(set))
    for name, fg in per_file.items():
        for s, o in fg.subject_objects(RDF.type):
            typed_in[s][name].add(o)
    conflicts = []
    for s, by_file in typed_in.items():
        classes = set().union(*by_file.values())
        if len(by_file) > 1 and len(classes) > 1:
            conflicts.append(f"{short(s)}: " + ", ".join(f"{f}={sorted(short(c) for c in cs)}" for f, cs in by_file.items()))
    rep.add("GAGAL" if conflicts else "OK", f"kelas bentrok antar file: {len(conflicts)}", conflicts)

    # 2. pelanggaran disjoint di graf gabungan
    disjoint_sets = []
    for node in onto.subjects(RDF.type, URIRef("http://www.w3.org/2002/07/owl#AllDisjointClasses")):
        members = onto.value(node, URIRef("http://www.w3.org/2002/07/owl#members"))
        disjoint_sets.append(list(onto.items(members)))
    violations = []
    for s in set(g.subjects(RDF.type, None)):
        sup = set()
        for c in classes_of(g, s):
            sup |= set(onto.transitive_objects(c, RDFS.subClassOf))
        for members in disjoint_sets:
            hit = [m for m in members if m in sup]
            if len(hit) > 1:
                violations.append(f"{short(s)}: {', '.join(short(h) for h in hit)}")
    rep.add("GAGAL" if violations else "OK", f"pelanggaran kelas disjoint: {len(violations)}", violations)

    # 3. uri proyek yang dirujuk sebagai objek tetapi tidak punya kelas di file mana pun
    dangling = defaultdict(set)
    for s, p, o in g:
        if p == RDF.type or not isinstance(o, URIRef) or not str(o).startswith(BASE):
            continue
        if str(o).startswith(str(KGMM)):
            continue
        if (o, RDF.type, None) not in g:
            dangling[short(p)].add(short(o))
    details = [f"{p}: {len(v)} target, misalnya {', '.join(sorted(v)[:4])}" for p, v in sorted(dangling.items())]
    rep.add("PERINGATAN" if dangling else "OK",
            f"target relasi tanpa kelas: {sum(len(v) for v in dangling.values())}", details)

    # 4. jenis target relasi lintas modalitas dan entitas
    checks = [
        (KGMM.refersToFigure, KGMM.VisualAsset), (KGMM.refersToTable, KGMM.Table),
        (KGMM.explains, KGMM.MultimodalAsset), (KGMM.mentions, KGMM.DomainEntity),
        (KGMM.depicts, KGMM.DomainEntity), (KGMM.coOccursWith, KGMM.DomainEntity),
        (KGMM.evidence, KGMM.MultimodalAsset),
    ]
    for prop, cls in checks:
        targets = set(g.objects(None, prop))
        wrong = sorted(short(t) for t in targets if classes_of(g, t) and not is_a(onto, g, t, cls))
        missing = sorted(short(t) for t in targets if not classes_of(g, t))
        status = "GAGAL" if wrong else ("PERINGATAN" if missing else "OK")
        rep.add(status, f"target {short(prop)} ({len(targets)}) harus {short(cls)}: {len(wrong)} salah jenis, {len(missing)} belum punya kelas",
                [f"salah jenis {t}" for t in wrong] + [f"belum ada kelas {t}" for t in missing])

    # 5. entitas harus memakai id seed atau entitas baru yang terdaftar
    with (ROOT / "corpus" / "entities_seed.csv").open(encoding="utf-8-sig") as f:
        known = {r["entity_id"] for r in csv.DictReader(f)}
    new_file = ROOT / "scripts" / "entity_rules" / "new_entities.csv"
    if new_file.exists():
        with new_file.open(encoding="utf-8-sig") as f:
            known |= {r["entity_id"] for r in csv.DictReader(f)}
    used = {str(o)[len(ENT):] for s, p, o in g if isinstance(o, URIRef) and str(o).startswith(ENT)}
    used |= {str(s)[len(ENT):] for s in g.subjects() if str(s).startswith(ENT)}
    unknown = sorted(used - known)
    rep.add("PERINGATAN" if unknown else "OK", f"id entitas di luar seed dan new_entities.csv: {len(unknown)}", unknown)

    # 6. setiap aset punya tepat satu halaman yang tersambung ke dokumen
    page_issues = []
    for cname in ASSET_CLASSES:
        for a in g.subjects(RDF.type, KGMM[cname]):
            pages = list(g.objects(a, KGMM.onPage))
            if len(pages) != 1:
                page_issues.append(f"{short(a)} punya {len(pages)} onPage")
            elif g.value(pages[0], KGMM.pageOf) is None:
                page_issues.append(f"{short(a)}: halaman {short(pages[0])} tanpa pageOf")
    rep.add("GAGAL" if page_issues else "OK", f"aset tanpa halaman yang valid: {len(page_issues)}", page_issues)

    # 7. assertion harus punya edge langsung yang sama
    asrt_issues = []
    for a in g.subjects(RDF.type, KGMM.Assertion):
        s, p, o = (g.value(a, KGMM.assertSubject), g.value(a, KGMM.assertPredicate), g.value(a, KGMM.assertObject))
        if None in (s, p, o):
            asrt_issues.append(f"{short(a)} tidak lengkap")
        elif (s, p, o) not in g:
            asrt_issues.append(f"{short(a)} tanpa edge {short(s)} {short(p)} {short(o)}")
        if not list(g.objects(a, KGMM.evidence)):
            asrt_issues.append(f"{short(a)} tanpa bukti")
    rep.add("GAGAL" if asrt_issues else "OK", f"assertion bermasalah: {len(asrt_issues)}", asrt_issues)

    # 8. query cq dijalankan di graf gabungan tanpa reasoning, seperti di backend
    rows = []
    for q in sorted((ROOT / "ontology" / "queries").glob("*.rq")):
        n = len(list(g.query(q.read_text(encoding="utf-8"))))
        rows.append((q.stem, n))
    empty = [name for name, n in rows if n == 0 and name.startswith("cq")]
    rep.add("PERINGATAN" if empty else "OK", f"query cq yang masih kosong: {len(empty)}",
            [f"{name}: {n} baris" for name, n in rows])

    # 9. ringkasan kelas
    counts = defaultdict(int)
    for s, o in g.subject_objects(RDF.type):
        if str(o).startswith(str(KGMM)) and (o, RDF.type, None) in onto:
            counts[short(o)] += 1
    rep.add("INFO", "jumlah instance per kelas", [f"{c}: {n}" for c, n in sorted(counts.items(), key=lambda kv: -kv[1])])
    return rep


def main():
    ap = argparse.ArgumentParser(description="uji penggabungan semua file rdf")
    ap.add_argument("--data", type=Path, default=ROOT / "data")
    ap.add_argument("--strict", action="store_true", help="peringatan juga dianggap gagal")
    ap.add_argument("--limit", type=int, default=8, help="jumlah detail per temuan")
    args = ap.parse_args()
    rep = run(args.data)
    rep.print(args.limit)
    return 1 if rep.failed(args.strict) else 0


if __name__ == "__main__":
    sys.exit(main())
