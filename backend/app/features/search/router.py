# pencarian entitas dan aset pada knowledge graph
import re

import httpx
from fastapi import APIRouter, Query
from rdflib import Literal

from app.core import store
from app.core.responses import fail, ok

router = APIRouter(prefix="/api/search", tags=["search"])

ENT_NS = "http://example.org/kgmm/entity/"
KGMM_NS = "http://example.org/kgmm/ontology#"
WD_NS = "http://www.wikidata.org/entity/"
MAX_Q = 100
MAX_LIMIT = 50
ASSET_KINDS = ("TextChunk", "TableRow", "Table", "Chart", "Diagram", "Image")
SNIPPET = 110

ENTITY_QUERY = """
SELECT ?e ?type ?label ?alt ?desc ?wd WHERE {
  ?e a ?type .
  ?type rdfs:subClassOf* kgmm:DomainEntity .
  FILTER(STRSTARTS(STR(?e), STR(ent:)) && STRSTARTS(STR(?type), STR(kgmm:)))
  OPTIONAL { ?e rdfs:label ?label }
  OPTIONAL { ?e skos:altLabel ?alt }
  OPTIONAL { ?e <http://purl.org/dc/terms/description> ?desc }
  OPTIONAL { ?e owl:sameAs|skos:closeMatch ?wd . FILTER(STRSTARTS(STR(?wd), STR(wd:))) }
}
"""
MENTION_QUERY = """
SELECT ?e (COUNT(DISTINCT ?asset) AS ?n) WHERE { ?asset kgmm:mentions|kgmm:depicts ?e } GROUP BY ?e
"""
DOC_QUERY = """
SELECT DISTINCT ?e ?doc WHERE {
  ?asset kgmm:mentions|kgmm:depicts ?e .
  ?asset (kgmm:onPage|^kgmm:hasRow/kgmm:onPage)/kgmm:pageOf/kgmm:docId ?doc .
}
"""


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def score_entity(q: str, eid: str, label: str, alts: list[str]) -> int:
    """skor sederhana, cocok persis lebih tinggi dari awalan, awalan kata, lalu sebagian"""
    nq = _norm(q)
    if not nq:
        return 1
    best = 0
    for name in [eid, label, *alts]:
        n = _norm(name)
        if not n:
            continue
        if n == nq or n.replace(" ", "") == nq.replace(" ", ""):
            best = max(best, 100)
        elif n.startswith(nq):
            best = max(best, 80)
        elif any(w.startswith(nq) for w in n.split()):
            best = max(best, 60)
        elif len(nq) >= 3 and nq in n:
            best = max(best, 40)
    return best


def snippet(text: str, q: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    i = text.lower().find(q.lower())
    if i < 0:
        return text[: SNIPPET * 2] + ("..." if len(text) > SNIPPET * 2 else "")
    start, end = max(0, i - SNIPPET), min(len(text), i + len(q) + SNIPPET)
    return ("..." if start else "") + text[start:end] + ("..." if end < len(text) else "")


def search_entities(q: str, type_: str | None) -> tuple[list[dict], dict[str, int]]:
    merged: dict[str, dict] = {}
    for r in store.rows(ENTITY_QUERY):
        uri = r["e"]
        item = merged.setdefault(uri, {
            "id": uri[len(ENT_NS):], "uri": uri, "label": r.get("label") or uri[len(ENT_NS):],
            "type": r["type"][len(KGMM_NS):], "altLabels": [], "description": r.get("desc"),
            "wikidata": r.get("wd"), "mentions": 0, "documents": [],
        })
        if r.get("alt") and r["alt"] not in item["altLabels"]:
            item["altLabels"].append(r["alt"])
    for r in store.rows(MENTION_QUERY):
        if r["e"] in merged:
            merged[r["e"]]["mentions"] = int(r["n"])
    for r in store.rows(DOC_QUERY):
        if r["e"] in merged:
            merged[r["e"]]["documents"].append(r["doc"])
    for item in merged.values():
        item["altLabels"].sort()
        item["documents"].sort()

    hits = []
    for item in merged.values():
        s = score_entity(q, item["id"], item["label"], item["altLabels"])
        if s:
            hits.append((s, item))
    types: dict[str, int] = {}
    for _, item in hits:
        types[item["type"]] = types.get(item["type"], 0) + 1
    if type_:
        hits = [h for h in hits if h[1]["type"] == type_]
    hits.sort(key=lambda h: (-h[0], -h[1]["mentions"], h[1]["label"].lower()))
    return [dict(item, score=s) for s, item in hits], types


def search_assets(q: str, limit: int) -> tuple[list[dict], int]:
    needle = Literal(q.lower()).n3()
    kinds = " ".join(f"kgmm:{k}" for k in ASSET_KINDS)
    found = store.rows(f"""
        SELECT ?a ?kind ?text ?doc ?page WHERE {{
          ?a kgmm:textContent|kgmm:caption ?text .
          FILTER(CONTAINS(LCASE(STR(?text)), {needle}))
          ?a a ?kind .
          VALUES ?kind {{ {kinds} }}
          OPTIONAL {{
            ?a kgmm:onPage|^kgmm:hasRow/kgmm:onPage ?p .
            ?p kgmm:pageNumber ?page ; kgmm:pageOf/kgmm:docId ?doc .
          }}
        }}""")
    seen: dict[str, dict] = {}
    for r in found:
        if r["a"] in seen:
            continue
        hits = r["text"].lower().count(q.lower())
        seen[r["a"]] = {
            "id": r["a"].rsplit("/", 1)[-1], "uri": r["a"], "kind": r["kind"][len(KGMM_NS):],
            "docId": r.get("doc"), "page": int(r["page"]) if r.get("page") else None,
            "snippet": snippet(r["text"], q), "hits": hits, "entities": [],
        }
    ranked = sorted(seen.values(), key=lambda a: (-a["hits"], a["docId"] or "", a["page"] or 0, a["id"]))
    top = ranked[:limit]
    if top:
        values = " ".join(f"<{a['uri']}>" for a in top)
        by_uri = {a["uri"]: a for a in top}
        for r in store.rows(f"""
            SELECT ?a ?e ?label WHERE {{
              VALUES ?a {{ {values} }}
              ?a kgmm:mentions|kgmm:depicts ?e . OPTIONAL {{ ?e rdfs:label ?label }}
            }} ORDER BY ?label"""):
            ents = by_uri[r["a"]]["entities"]
            eid = r["e"][len(ENT_NS):] if r["e"].startswith(ENT_NS) else r["e"]
            if all(x["id"] != eid for x in ents):
                ents.append({"id": eid, "label": r.get("label") or eid})
    return top, len(ranked)


@router.get("")
def search(
    q: str = "",
    type: str | None = Query(None, description="filter tipe entitas, misalnya Company atau Mineral"),
    limit: int = Query(20, ge=1, le=MAX_LIMIT),
):
    q = q.strip()
    if len(q) > MAX_Q:
        return fail(f"query maksimal {MAX_Q} karakter", 400)
    if type and not re.fullmatch(r"[A-Za-z]+", type):
        return fail("tipe entitas tidak valid", 400)
    try:
        entities, types = search_entities(q, type)
        assets, asset_total = search_assets(q, limit) if len(q) >= 2 and not type else ([], 0)
    except httpx.HTTPError:  # mode fuseki, triplestore mati
        return fail("triplestore tidak bisa diakses", 503)
    return ok({
        "query": q,
        "type": type,
        "entities": entities[:limit],
        "entityTotal": len(entities),
        "types": [{"type": t, "count": c} for t, c in sorted(types.items(), key=lambda kv: (-kv[1], kv[0]))],
        "assets": assets,
        "assetTotal": asset_total,
    })
