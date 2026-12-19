# retrieval subgraf graphrag (task 15), pic abid
# alur: entity linking -> ekspansi subgraf lewat sparql (hop 1, rujukan, multi-hop domain, kookurensi)
# -> skor gabungan (graf + bm25) -> diversifikasi -> paket bukti kg-to-text untuk llm
import math
import re
import threading
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from urllib.parse import quote

from app.core import config, store

from . import queries as Q
from .linking import STOPWORDS, Entity, Linker, Link, tokens

KGR = "http://example.org/kgmm/resource/"
ENT = "http://example.org/kgmm/entity/"
KGMM = "http://example.org/kgmm/ontology#"

KIND_LABEL = {
    "TextChunk": "Teks", "Table": "Tabel", "TableRow": "Baris tabel",
    "Chart": "Grafik", "Diagram": "Diagram", "Image": "Gambar",
    "Fact": "Fakta graf", "Graph": "Ringkasan graf",
}
VISUAL = {"Chart", "Diagram", "Image"}
PREDICATE_LABEL = {
    "investsIn": "berinvestasi di", "operatesIn": "beroperasi di", "producesMineral": "memproduksi",
    "enactedBy": "diberlakukan oleh", "affects": "memengaruhi", "requiresMineral": "membutuhkan mineral",
    "isChemistryOf": "adalah kimia untuk",
}

MAX_EVIDENCE = 14
MAX_PER_PAGE = 3
MAX_ROWS_PER_TABLE = 4
MAX_BLOCKS = 12
IDF_CAP = 3.0


def local(uri: str) -> str:
    for ns in (KGR, ENT, KGMM):
        if uri.startswith(ns):
            return uri[len(ns):]
    return uri.rsplit("/", 1)[-1].rsplit("#", 1)[-1]


@dataclass
class Asset:
    id: str
    kind: str
    doc: str
    page: int
    text: str = ""
    caption: str = ""
    description: str = ""
    number: str = ""
    image: str = ""
    table: str = ""
    legends: str = ""
    order: int = 0

    def search_text(self) -> str:
        return " ".join(x for x in (self.caption, self.text, self.legends, self.description) if x)


@dataclass
class Evidence:
    id: str
    kind: str
    title: str
    blocks: list[str]
    score: float
    doc: str = ""
    page: int = 0
    asset: Asset | None = None
    via: list[str] = field(default_factory=list)
    entities: list[str] = field(default_factory=list)

    @property
    def source(self) -> str:
        if self.kind == "Graph":
            return f"ent:{self.id}"
        return f"kgr:{self.id}"


class Bm25:
    def __init__(self, docs: dict[str, list[str]], k1: float = 1.4, b: float = 0.75):
        self.k1, self.b = k1, b
        self.tf = {k: Counter(v) for k, v in docs.items()}
        self.len = {k: len(v) for k, v in docs.items()}
        self.avg = (sum(self.len.values()) / len(self.len)) if self.len else 1.0
        df = Counter(t for v in docs.values() for t in set(v))
        n = len(docs)
        self.idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}

    def scores(self, query: list[str]) -> dict[str, float]:
        out: dict[str, float] = defaultdict(float)
        terms = [t for t in set(query) if t in self.idf]
        for key, tf in self.tf.items():
            dl = self.len[key] or 1
            s = 0.0
            for t in terms:
                f = tf.get(t)
                if f:
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / self.avg))
            if s:
                out[key] = s
        return out


def search_tokens(text: str) -> list[str]:
    return [t for t in tokens(text) if t not in STOPWORDS and len(t) > 1]


# ---------- indeks ----------

class Index:
    def __init__(self) -> None:
        self.assets: dict[str, Asset] = {}
        self.entities: dict[str, Entity] = {}
        self.rows_of: dict[str, list[str]] = defaultdict(list)
        t0 = time.perf_counter()
        for r in store.rows(Q.INDEX_ASSETS):
            aid = local(r["a"])
            if aid in self.assets:
                continue
            a = Asset(
                id=aid, kind=local(r["type"]), doc=r["doc"], page=int(r["page"]),
                text=r.get("text", ""), caption=r.get("caption", ""), description=r.get("desc", ""),
                number=r.get("num", ""), image=r.get("img", ""), table=local(r["table"]) if r.get("table") else "",
                order=int(float(r.get("order", 0) or 0)),
            )
            self.assets[aid] = a
            if a.table:
                self.rows_of[a.table].append(aid)
        for r in store.rows(Q.INDEX_LEGENDS):
            aid = local(r["a"])
            if aid in self.assets:
                self.assets[aid].legends = r["labels"]
        for r in store.rows(Q.INDEX_ENTITIES):
            eid = local(r["e"])
            e = self.entities.get(eid)
            if e is None:
                e = self.entities[eid] = Entity(eid, r.get("label", eid), local(r["type"]))
            if r.get("alt") and r["alt"] not in e.alts:
                e.alts.append(r["alt"])
            e.description = e.description or r.get("desc", "")
            e.wikidata = e.wikidata or r.get("wd", "")
        for r in store.rows(Q.INDEX_MENTION_COUNTS):
            eid = local(r["e"])
            if eid in self.entities:
                self.entities[eid].mentions = int(r["n"])
        self.linker = Linker(self.entities)
        self.bm25 = Bm25({k: search_tokens(a.search_text()) for k, a in self.assets.items()})
        n = max(1, len(self.assets))
        self.entity_idf = {k: math.log(1 + n / (1 + e.mentions)) for k, e in self.entities.items()}
        self.load_ms = round((time.perf_counter() - t0) * 1000)


_index: Index | None = None
_index_key: tuple | None = None
_lock = threading.Lock()


def get_index() -> Index:
    """indeks dibangun ulang otomatis bila jumlah triple berubah (misal setelah /api/admin/reload)"""
    global _index, _index_key
    key = (config.STORE_MODE, store.triple_count())
    with _lock:
        if _index is None or _index_key != key:
            _index = Index()
            _index_key = key
        return _index


# ---------- retrieval ----------

@dataclass
class Retrieval:
    links: list[Link]
    evidence: list[Evidence]
    subgraph: dict
    queries: list[dict]
    keywords: list[str]


def _sentences(text: str) -> list[str]:
    text = re.sub(r"\s+", " ", text).strip()
    parts = re.split(r"(?<=[.!?;])\s+(?=[A-Z0-9(\"'])", text)
    out: list[str] = []
    for p in parts:
        p = p.strip()
        if not p:
            continue
        if out and len(p) < 40:
            out[-1] += " " + p
        else:
            out.append(p)
    return out


def _clip_blocks(blocks: list[str]) -> list[str]:
    if len(blocks) <= MAX_BLOCKS:
        return blocks
    return blocks[: MAX_BLOCKS - 1] + [" ".join(blocks[MAX_BLOCKS - 1:])]


def asset_title(a: Asset, index: Index) -> str:
    kind = KIND_LABEL.get(a.kind, a.kind)
    if a.kind == "TableRow" and a.table in index.assets:
        t = index.assets[a.table]
        head = f"Table {t.number}" if t.number else "Tabel"
        cap = f": {t.caption}" if t.caption else ""
        return f"{a.doc} hlm. {a.page} · Baris {head}{cap}"
    if a.number:
        name = "Table" if a.kind == "Table" else "Figure"
        label = f"{name} {a.number}"
    else:
        return f"{a.doc} hlm. {a.page} · {kind}" + (f": {a.caption}" if a.caption else "")
    cap = f": {a.caption}" if a.caption else ""
    return f"{a.doc} hlm. {a.page} · {label} ({kind}){cap}"


def asset_blocks(a: Asset, index: Index) -> list[str]:
    blocks: list[str] = []
    if a.kind in VISUAL:
        if a.caption:
            blocks.append(f"Caption asli dari dokumen: {a.caption}")
        if a.legends:
            blocks.append(f"Label legenda/sumbu yang terbaca: {a.legends}")
        if a.description:
            blocks.append(f"Deskripsi buatan AI (VLM), bukan kutipan dokumen: {a.description}")
    elif a.kind == "TableRow":
        t = index.assets.get(a.table)
        if t and t.text:
            header = t.text.split(" | ", 1)[0]
            blocks.append(f"Kolom tabel: {header}")
        blocks.append(f"Isi baris: {a.text}")
    elif a.kind == "Table":
        if a.caption:
            blocks.append(f"Judul tabel: {a.caption}")
        blocks.extend(f"Baris: {row}" for row in a.text.split(" | ")[:MAX_BLOCKS - 1] if row.strip())
    else:
        blocks.extend(_sentences(a.text))
    return _clip_blocks([b for b in blocks if b.strip()]) or [a.caption or a.id]


VISUAL_WORDS = {"visual", "gambar", "grafik", "chart", "diagram", "figure", "figur", "image", "foto", "plot", "peta"}
TABLE_WORDS = {"tabel", "table"}
COOC_PHRASES = ("muncul bersama", "co occur", "cooccur", "berkaitan dengan", "terkait dengan", "bersamaan")
NUMBERED_REF = re.compile(r"\b(figure|fig|gambar|grafik|table|tabel)\s+(\d+(?:\.\d+)?)", re.I)
DOC_HINTS = {"bset": "BSET2024", "gevo": "GEVO2026", "global ev outlook": "GEVO2026",
             "gcmo": "GCMO2026", "critical minerals": "GCMO2026"}


@dataclass
class Intent:
    visual: bool
    table: bool
    cooccurrence: bool
    numbered: list[tuple[str, str]]  # (jenis, nomor)
    docs: set[str]


def detect_intent(question: str) -> Intent:
    toks = set(tokens(question))
    nq = " ".join(tokens(question))
    numbered = []
    for kind, num in NUMBERED_REF.findall(question):
        numbered.append(("Table" if kind.lower() in ("table", "tabel") else "Figure", num))
    return Intent(
        visual=bool(toks & VISUAL_WORDS), table=bool(toks & TABLE_WORDS),
        cooccurrence=any(p in nq for p in COOC_PHRASES),
        numbered=numbered, docs={d for k, d in DOC_HINTS.items() if k in nq},
    )


def retrieve(question: str, history_question: str = "") -> Retrieval:
    index = get_index()
    key = (id(index), question, history_question)
    cached = _cache.get(key)
    if cached is not None:
        return cached
    result = _retrieve(index, question, history_question)
    if len(_cache) > 128:
        _cache.clear()
    _cache[key] = result
    return result


_cache: dict[tuple, Retrieval] = {}


def _retrieve(index: Index, question: str, history_question: str) -> Retrieval:
    links = index.linker.link(question)
    if not links and history_question:
        links = index.linker.link(history_question)
    seed_ids = [link.id for link in links]
    keywords = search_tokens(question)
    intent = detect_intent(question)
    executed: list[dict] = []

    def run(name: str, template: str, ids: list[str]) -> list[dict]:
        q = Q.fill(template, ids)
        executed.append({"name": name, "query": q.strip()})
        return store.rows(q)

    score: dict[str, float] = defaultdict(float)
    via: dict[str, set[str]] = defaultdict(set)
    ents_of: dict[str, set[str]] = defaultdict(set)
    nodes: dict[str, dict] = {}
    edges: dict[tuple, dict] = {}

    def node(nid: str, label: str, group: str) -> None:
        nodes.setdefault(nid, {"id": nid, "label": label, "group": group})

    def edge(s: str, t: str, label: str) -> None:
        edges.setdefault((s, t, label), {"source": s, "target": t, "label": label})

    for link in links:
        node(f"ent:{link.id}", link.label, "entity-seed")

    facts: list[dict] = []
    cooc: list[dict] = []
    if seed_ids:
        # hop 1
        for r in run("hop1_aset_entitas", Q.HOP_ASSETS, seed_ids):
            aid, eid, rel = local(r["a"]), local(r["e"]), local(r["rel"])
            if aid not in index.assets:
                continue
            w = 1.3 if rel == "depicts" else 1.0
            # idf entitas dinormalisasi 0-1, entitas umum (misal EV) berbobot kecil
            if eid not in ents_of[aid]:
                score[aid] += w * min(index.entity_idf.get(eid, 1.0), IDF_CAP) / IDF_CAP
            via[aid].add(rel)
            ents_of[aid].add(eid)
        # hop 2, rujukan teks ke visual / tabel
        for r in run("hop2_rujukan_visual", Q.HOP_REFERENCES, seed_ids):
            src, tgt, rel = local(r["src"]), local(r["tgt"]), local(r["rel"])
            if tgt not in index.assets:
                continue
            score[tgt] += 0.6
            via[tgt].add(f"{rel} dari {src}")
            if r.get("method"):
                via[tgt].add(f"metode {r['method']}")
        # multi-hop domain, lalu fakta ber-bukti
        neighbours = run("multihop_relasi_domain", Q.HOP_DOMAIN_NEIGHBOURS, seed_ids)
        reach = list(dict.fromkeys(seed_ids + [local(r["n"]) for r in neighbours]))[:25]
        facts = run("fakta_domain_berbukti", Q.DOMAIN_FACTS, reach)
        cooc = run("kookurensi", Q.CO_OCCURRENCE, seed_ids)

    # bm25 atas seluruh aset, menangkap pertanyaan tanpa entitas dan memberi peringkat isi
    lexical = index.bm25.scores(keywords)
    top_lex = max(lexical.values()) if lexical else 1.0
    kw = set(keywords)
    for aid, s in lexical.items():
        score[aid] += 2.0 * s / top_lex
        if kw:
            present = kw & set(index.bm25.tf[aid])
            score[aid] += 1.2 * len(present) / len(kw)

    # cakupan entitas, aset yang memuat banyak entitas pertanyaan lebih relevan
    if len(seed_ids) > 1:
        for aid, ents in ents_of.items():
            score[aid] += 0.6 * (len(ents) - 1)

    # intent pertanyaan: minta visual, tabel, rujukan bernomor, atau dokumen tertentu
    for aid in list(score):
        a = index.assets[aid]
        if intent.visual and a.kind in VISUAL:
            score[aid] *= 1.5
        if intent.table and a.kind in ("Table", "TableRow"):
            score[aid] *= 1.4
        if intent.docs and a.doc in intent.docs:
            score[aid] *= 1.2
    for kind, num in intent.numbered:
        for aid, a in index.assets.items():
            target = a.table and index.assets.get(a.table)
            if a.number == num and ((kind == "Table") == (a.kind == "Table")):
                score[aid] += 3.0
                via[aid].add(f"rujukan eksplisit {kind} {num}")
            elif target and target.number == num and kind == "Table":
                score[aid] += 1.5

    # fakta domain menjadi bukti tersendiri, aset buktinya ikut naik
    fact_evidence: list[Evidence] = []
    seen_facts: set[str] = set()
    fact_boost: dict[str, float] = {}
    for r in facts:
        asrt = local(r["asrt"])
        s, p, o = local(r["s"]), local(r["p"]), local(r["o"])
        node(f"ent:{s}", index.entities[s].label if s in index.entities else s, "entity")
        node(f"ent:{o}", index.entities[o].label if o in index.entities else o, "entity")
        edge(f"ent:{s}", f"ent:{o}", p)
        ev = local(r["ev"]) if r.get("ev") else ""
        if ev in index.assets:
            boost = 1.0 if (s in seed_ids or o in seed_ids) else 0.6
            # satu aset bisa jadi bukti banyak fakta, boost hanya diambil yang terbesar
            if boost > fact_boost.get(ev, 0.0):
                score[ev] += boost - fact_boost.get(ev, 0.0)
                fact_boost[ev] = boost
            via[ev].add(f"bukti fakta {s} {p} {o}")
        if asrt in seen_facts:
            continue
        seen_facts.add(asrt)
        a = index.assets.get(ev)
        blocks = [f"Fakta graf: {s} {p} {o} ({_label(index, s)} {PREDICATE_LABEL.get(p, p)} {_label(index, o)})."]
        if r.get("quote"):
            blocks.append(f"Kutipan bukti: {r['quote']}")
        hop = 1 if (s in seed_ids or o in seed_ids) else 2
        fact_evidence.append(Evidence(
            id=asrt, kind="Fact", title=f"Fakta graf (hop {hop}): {_label(index, s)} → {_label(index, o)}"
            + (f" · bukti {a.doc} hlm. {a.page}" if a else ""),
            blocks=blocks, score=3.0 if hop == 1 else 2.2, doc=a.doc if a else "", page=a.page if a else 0,
            asset=a, via=["assertion"], entities=[s, o],
        ))

    # ringkasan kookurensi per entitas seed, kg-to-text
    graph_evidence: list[Evidence] = []
    by_seed: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for r in cooc:
        by_seed[local(r["e"])].append((local(r["other"]), int(r["n"])))
    for eid, pairs in by_seed.items():
        pairs = pairs[:10]
        for other, n in pairs[:6]:
            node(f"ent:{other}", _label(index, other), "entity")
            edge(f"ent:{eid}", f"ent:{other}", f"coOccursWith ({n})")
        listing = "; ".join(f"{_label(index, o)} ({n} aset bukti)" for o, n in pairs)
        e = index.entities.get(eid)
        blocks = [f"Entitas yang muncul bersama {_label(index, eid)} di teks, tabel, dan visual korpus: {listing}."]
        if e and e.description:
            blocks.append(f"Deskripsi Wikidata untuk {_label(index, eid)}: {e.description}.")
        graph_evidence.append(Evidence(
            id=eid, kind="Graph", title=f"Ringkasan graf: kookurensi {_label(index, eid)}",
            blocks=blocks, score=6.0 if intent.cooccurrence else 1.5, via=["coOccursWith"], entities=[eid],
        ))

    # pilih aset dengan diversifikasi halaman dan tabel
    ranked = sorted(score.items(), key=lambda kv: -kv[1])
    chosen: list[Evidence] = []
    per_page: Counter = Counter()
    per_table: Counter = Counter()
    slots = MAX_EVIDENCE - min(len(fact_evidence), 5) - min(len(graph_evidence), 2)
    for aid, s in ranked:
        if len(chosen) >= slots:
            break
        a = index.assets[aid]
        page_key = (a.doc, a.page)
        if per_page[page_key] >= MAX_PER_PAGE:
            continue
        if a.kind == "TableRow":
            if per_table[a.table] >= MAX_ROWS_PER_TABLE:
                continue
            per_table[a.table] += 1
        per_page[page_key] += 1
        chosen.append(_asset_evidence(a, s, index, via[aid], ents_of[aid]))

    # jamin ada minimal satu visual bila tersedia, agar jawaban benar-benar multimodal
    if not any(ev.kind in VISUAL for ev in chosen):
        for aid, s in ranked:
            a = index.assets[aid]
            if a.kind in VISUAL and s > 0.5:
                if chosen and len(chosen) >= slots:
                    chosen.pop()
                chosen.append(_asset_evidence(a, s, index, via[aid], ents_of[aid]))
                break

    fact_evidence.sort(key=lambda ev: -ev.score)
    evidence = fact_evidence[:5] + graph_evidence[:2] + chosen
    evidence.sort(key=lambda ev: -ev.score)

    for ev in evidence:
        if ev.kind in ("Fact", "Graph"):
            continue
        nid = f"kgr:{ev.id}"
        node(nid, ev.title.split(" · ")[-1][:60], ev.kind)
        for eid in ev.entities:
            if f"ent:{eid}" in nodes:
                edge(nid, f"ent:{eid}", "depicts" if ev.kind in VISUAL else "mentions")
        node(f"kgr:{ev.doc}_p{ev.page}", f"{ev.doc} hlm. {ev.page}", "page")
        edge(nid, f"kgr:{ev.doc}_p{ev.page}", "onPage")

    return Retrieval(
        links=links, evidence=evidence,
        subgraph={"nodes": list(nodes.values()), "edges": list(edges.values())},
        queries=executed, keywords=keywords,
    )


def _label(index: Index, eid: str) -> str:
    e = index.entities.get(eid)
    return e.label if e else eid


def _asset_evidence(a: Asset, s: float, index: Index, via: set[str], ents: set[str]) -> Evidence:
    return Evidence(
        id=a.id, kind=a.kind, title=asset_title(a, index), blocks=asset_blocks(a, index), score=round(s, 3),
        doc=a.doc, page=a.page, asset=a, via=sorted(via), entities=sorted(ents),
    )


def evidence_card(n: int, ev: Evidence) -> dict:
    """bentuk sitasi untuk frontend, url relatif ke backend seperti entity view"""
    a = ev.asset
    card = {
        "n": n, "id": ev.id, "source": ev.source, "kind": ev.kind, "kindLabel": KIND_LABEL.get(ev.kind, ev.kind),
        "title": ev.title, "blocks": ev.blocks, "score": ev.score, "via": ev.via, "entities": ev.entities,
        "docId": ev.doc or None, "page": ev.page or None,
    }
    if a:
        card["assetId"] = a.id
        if a.number:
            card["number"] = a.number
        if a.caption:
            card["caption"] = a.caption
        path = a.image
        if path.startswith("assets/") and ".." not in path.split("/"):
            card["imageUrl"] = "/api/entity/assets/" + quote(path[7:], safe="/")
        if a.doc and a.page:
            card["sourceUrl"] = f"/api/entity/source/{quote(a.doc, safe='')}#page={a.page}"
    card["entityLink"] = ev.source
    return card
