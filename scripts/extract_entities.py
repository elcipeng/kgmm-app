# ekstraksi domain entity dan relasi co_occurs_with ke rdf
#
# input  corpus/entities_seed.csv, corpus/numbered_assets.csv, scripts/entity_rules/*.csv,
#        data/*.ttl milik anggota lain (teks, baris tabel, caption visual, depicts)
# output data/entity.ttl (DomainEntity, mentions, coOccursWith, Assertion)
import argparse
import csv
import re
import sys
from collections import defaultdict
from itertools import combinations
from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF, RDFS, URIRef
from rdflib.namespace import SKOS

ROOT = Path(__file__).resolve().parents[1]
RULES = Path(__file__).resolve().parent / "entity_rules"
KGMM = Namespace("http://example.org/kgmm/ontology#")
KGR = Namespace("http://example.org/kgmm/resource/")
ENT = Namespace("http://example.org/kgmm/entity/")

# file milik aydin tidak dibaca ulang supaya hasilnya tidak bergantung pada keluaran sebelumnya
OWN_FILES = {"entity.ttl", "enrichment.ttl"}
# dua entitas dianggap co-occur kalau muncul bersama di minimal sekian aset
MIN_SUPPORT = 2
DOMAIN_PREDICATES = {
    "investsIn", "operatesIn", "locatedIn", "producesMineral", "requiresMineral",
    "isChemistryOf", "producesChemistry", "enactedBy", "affects",
}
ID_RE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*\Z")

# pdf memakai beberapa jenis tanda hubung dan kutip, disamakan dulu tanpa mengubah panjang teks
_TRANSLATE = str.maketrans({
    "‐": "-", "‑": "-", "‒": "-", "–": "-", "—": "-", "−": "-",
    " ": " ", " ": " ", "‘": "'", "’": "'", "“": '"', "”": '"',
})


def normalize(text: str) -> str:
    return text.translate(_TRANSLATE)


def squash(text: str) -> str:
    """untuk membandingkan kutipan, spasi berlebih diabaikan"""
    return re.sub(r"\s+", " ", normalize(text)).strip()


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def load_entities() -> dict[str, dict]:
    entities = {}
    for row in read_csv(ROOT / "corpus" / "entities_seed.csv"):
        entities[row["entity_id"]] = {"label": row["label"], "type": row["type"], "source": "seed"}
    for row in read_csv(RULES / "new_entities.csv"):
        eid = row["entity_id"]
        if eid in entities:
            raise SystemExit(f"entitas baru {eid} sudah ada di seed, hapus dari new_entities.csv")
        entities[eid] = {"label": row["label"], "type": row["type"], "source": "new", "note": row.get("note", "")}
    for eid in entities:
        if not ID_RE.match(eid):
            raise SystemExit(f"id entitas tidak sesuai kontrak: {eid}")
    return entities


def build_matchers(entities: dict[str, dict]) -> list[tuple[re.Pattern, str]]:
    """satu regex per alias, label seed otomatis ikut sebagai alias case-insensitive"""
    specs = [(re.escape(e["label"]), "ci", eid) for eid, e in entities.items()]
    for row in read_csv(RULES / "aliases.csv"):
        if row["entity_id"] not in entities:
            raise SystemExit(f"alias untuk entitas tak dikenal: {row['entity_id']}")
        specs.append((row["pattern"], row["case"], row["entity_id"]))
    matchers = []
    for pattern, case, eid in specs:
        flags = 0 if case == "cs" else re.IGNORECASE
        matchers.append((re.compile(rf"(?<![A-Za-z0-9])(?:{pattern})(?![A-Za-z0-9])", flags), eid))
    return matchers


def find_entities(text: str, matchers) -> list[tuple[int, int, str]]:
    """cari semua kemunculan, lalu ambil yang terpanjang dan tidak tumpang tindih.
    jadi 'lithium-ion' tidak ikut dihitung sebagai 'lithium', dan 'battery electric vehicle' jadi BEV"""
    text = normalize(text)
    hits = []
    for rx, eid in matchers:
        hits += [(m.start(), m.end(), eid) for m in rx.finditer(text)]
    hits.sort(key=lambda h: (h[0], -(h[1] - h[0])))
    chosen, last_end = [], -1
    for start, end, eid in hits:
        if start >= last_end:
            chosen.append((start, end, eid))
            last_end = end
    return chosen


def local(uri) -> str:
    return str(uri).rsplit("/", 1)[-1]


def load_sources(data_dir: Path) -> Graph:
    g = Graph()
    g.parse(ROOT / "ontology" / "ontology.ttl")
    for f in sorted(data_dir.glob("*.ttl")):
        if f.name not in OWN_FILES:
            g.parse(f)
    return g


def collect_texts(g: Graph) -> dict[URIRef, str]:
    """teks per aset, satuan co-occurrence adalah aset ini"""
    texts = {}
    for s in g.subjects(RDF.type, KGMM.TextChunk):
        texts[s] = " ".join(str(o) for o in g.objects(s, KGMM.textContent))
    for s in g.subjects(RDF.type, KGMM.TableRow):
        texts[s] = " ".join(str(o) for o in g.objects(s, KGMM.textContent))
    # untuk tabel cukup caption, isinya sudah diwakili baris tabel
    for s in g.subjects(RDF.type, KGMM.Table):
        texts[s] = " ".join(str(o) for o in g.objects(s, KGMM.caption))
    # caption visual dari image.ttl kalau sudah ada, kalau belum pakai judul di numbered_assets
    visuals = {s for c in (KGMM.Chart, KGMM.Diagram, KGMM.Image, KGMM.VisualAsset) for s in g.subjects(RDF.type, c)}
    for s in visuals:
        texts[s] = " ".join(str(o) for o in g.objects(s, KGMM.caption))
    for row in read_csv(ROOT / "corpus" / "numbered_assets.csv"):
        uri = KGR[row["asset_id"]]
        # hanya gambar yang memang ada di graf, dirujuk teks atau dibuat image.ttl
        if row["kind"] == "Figure" and not texts.get(uri) and ((None, None, uri) in g or (uri, None, None) in g):
            texts[uri] = row["title_first_line"]
    return {k: v for k, v in texts.items() if v.strip()}


def class_closure(onto: Graph, cls: URIRef) -> set[URIRef]:
    return set(onto.transitive_objects(cls, RDFS.subClassOf))


def check_assertions(rows, entities, g: Graph, texts) -> list[str]:
    errors = []
    for i, r in enumerate(rows, start=2):
        where = f"assertions.csv baris {i}"
        s, p, o, ev = r["subject"], r["predicate"], r["object"], r["evidence"]
        if s not in entities or o not in entities:
            errors.append(f"{where}: entitas {s if s not in entities else o} tidak dikenal")
            continue
        if p not in DOMAIN_PREDICATES:
            errors.append(f"{where}: predikat {p} bukan relasi domain di ontologi")
            continue
        for end, eid in (("domain", s), ("range", o)):
            expected = g.value(KGMM[p], RDFS.domain if end == "domain" else RDFS.range)
            if expected is not None and expected not in class_closure(g, KGMM[entities[eid]["type"]]):
                errors.append(f"{where}: {eid} ({entities[eid]['type']}) melanggar {end} {local(expected)} dari {p}")
        ev_uri = KGR[ev]
        if ev_uri not in texts:
            errors.append(f"{where}: aset bukti {ev} tidak ditemukan di data")
        elif squash(r["quote"]) not in squash(texts[ev_uri]):
            errors.append(f"{where}: kutipan tidak ditemukan persis di {ev}")
    return errors


def build(data_dir: Path, min_support: int = MIN_SUPPORT) -> tuple[Graph, dict]:
    entities = load_entities()
    matchers = build_matchers(entities)
    src = load_sources(data_dir)
    texts = collect_texts(src)

    alt_labels = defaultdict(set)
    for row in read_csv(RULES / "aliases.csv"):
        if row.get("alt_label"):
            alt_labels[row["entity_id"]].add(row["alt_label"])

    out = Graph()
    for prefix, ns in (("kgmm", KGMM), ("kgr", KGR), ("ent", ENT), ("skos", SKOS)):
        out.bind(prefix, ns)

    for eid, e in sorted(entities.items()):
        cls = KGMM[e["type"]]
        if (cls, RDF.type, URIRef("http://www.w3.org/2002/07/owl#Class")) not in src:
            raise SystemExit(f"tipe {e['type']} untuk {eid} tidak ada di ontologi")
        out.add((ENT[eid], RDF.type, cls))
        out.add((ENT[eid], RDFS.label, Literal(e["label"], lang="en")))
        for alt in sorted(alt_labels[eid] - {e["label"]}):
            out.add((ENT[eid], SKOS.altLabel, Literal(alt, lang="en")))
        if e.get("note"):
            out.add((ENT[eid], RDFS.comment, Literal(e["note"], lang="id")))

    # mentions dari teks
    per_asset: dict[URIRef, set[str]] = {}
    for asset, text in texts.items():
        found = {eid for _, _, eid in find_entities(text, matchers)}
        if found:
            per_asset[asset] = found
            for eid in found:
                out.add((asset, KGMM.mentions, ENT[eid]))

    # assertion domain hasil kurasi manual, kutipannya wajib persis ada di aset bukti
    rows = read_csv(RULES / "assertions.csv")
    errors = check_assertions(rows, entities, src, texts)
    if errors:
        raise SystemExit("assertion tidak valid:\n  " + "\n  ".join(errors))
    domain_asrt = 0
    for r in rows:
        s, p, o, ev = ENT[r["subject"]], KGMM[r["predicate"]], ENT[r["object"]], KGR[r["evidence"]]
        node = KGR[f"asrt_{r['subject']}_{r['predicate']}_{r['object']}"]
        if (node, RDF.type, KGMM.Assertion) not in out:
            domain_asrt += 1
        out.add((s, p, o))
        out.add((node, RDF.type, KGMM.Assertion))
        out.add((node, KGMM.assertSubject, s))
        out.add((node, KGMM.assertPredicate, p))
        out.add((node, KGMM.assertObject, o))
        out.add((node, KGMM.evidence, ev))
        out.add((node, KGMM.quote, Literal(squash(r["quote"]))))
        out.add((node, KGMM.extractedBy, KGMM.Manual))
        # aset bukti pasti menyebut subjek dan objeknya, termasuk entitas kebijakan yang tidak punya alias
        for e in (r["subject"], r["object"]):
            out.add((ev, KGMM.mentions, ENT[e]))
            per_asset.setdefault(ev, set()).add(e)

    # depicts dari image.ttl ikut dihitung untuk co-occurrence lintas modalitas
    for asset, ent in src.subject_objects(KGMM.depicts):
        if str(ent).startswith(str(ENT)) and local(ent) in entities:
            per_asset.setdefault(asset, set()).add(local(ent))

    # TableRow bukan MultimodalAsset, jadi bukti assertion memakai tabel induknya
    row_table = {row: table for table, row in src.subject_objects(KGMM.hasRow)}
    pair_assets = defaultdict(set)
    for asset, ents in per_asset.items():
        for a, b in combinations(sorted(ents), 2):
            pair_assets[(a, b)].add(row_table.get(asset, asset))
    pairs = {k: v for k, v in pair_assets.items() if len(v) >= min_support}
    for (a, b), assets in sorted(pairs.items()):
        out.add((ENT[a], KGMM.coOccursWith, ENT[b]))
        node = KGR[f"asrt_{a}_coOccursWith_{b}"]
        out.add((node, RDF.type, KGMM.Assertion))
        out.add((node, KGMM.assertSubject, ENT[a]))
        out.add((node, KGMM.assertPredicate, KGMM.coOccursWith))
        out.add((node, KGMM.assertObject, ENT[b]))
        out.add((node, KGMM.extractedBy, KGMM.TextParser))
        for asset in sorted(assets):
            out.add((node, KGMM.evidence, asset))

    mention_count = defaultdict(int)
    for _, _, o in out.triples((None, KGMM.mentions, None)):
        mention_count[local(o)] += 1
    stats = {
        "entities": len(entities),
        "assets_with_entity": len(per_asset),
        "mentions": sum(mention_count.values()),
        "co_occurrence_pairs": len(pairs),
        "domain_assertions": domain_asrt,
        "unmentioned": sorted(e for e in entities if not mention_count[e]),
        "top": sorted(mention_count.items(), key=lambda kv: -kv[1])[:10],
    }
    return out, stats


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", type=Path, default=ROOT / "data")
    ap.add_argument("--out", type=Path, default=ROOT / "data" / "entity.ttl")
    ap.add_argument("--min-support", type=int, default=MIN_SUPPORT)
    args = ap.parse_args()
    graph, stats = build(args.data, args.min_support)
    graph.serialize(args.out, format="turtle")
    print(f"[OK] {args.out.relative_to(ROOT) if args.out.is_relative_to(ROOT) else args.out}: {len(graph)} triple")
    for k, v in stats.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    sys.exit(main())
