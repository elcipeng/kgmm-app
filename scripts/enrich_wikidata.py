# enrichment entitas domain dari wikidata
#
# input  corpus/entities_seed.csv (qid), scripts/entity_rules/aliases.csv
# output data/enrichment.ttl (owl:sameAs atau skos:closeMatch, atribut wikidata)
#        scripts/entity_rules/wikidata_cache.json (hasil mentah, supaya bisa dijalankan ulang tanpa internet)
#
# aturan identitas sesuai CONTRACT.md: owl:sameAs hanya kalau label atau alias wikidata cocok
# dengan label/alias entitas kita, selain itu skos:closeMatch. atribut wikidata hanya disalin
# ke ent: untuk entitas yang sameAs, entitas closeMatch cukup ditautkan.
import argparse
import csv
import json
import re
import sys
import time
from pathlib import Path

import httpx
from rdflib import Graph, Literal, Namespace, RDF, RDFS, URIRef, XSD
from rdflib.namespace import DCTERMS, OWL, SKOS

ROOT = Path(__file__).resolve().parents[1]
RULES = Path(__file__).resolve().parent / "entity_rules"
CACHE = RULES / "wikidata_cache.json"
ENDPOINT = "https://query.wikidata.org/sparql"
ACTION_API = "https://www.wikidata.org/w/api.php"
MAX_WAIT = 120  # kalau wdqs minta menunggu lebih lama dari ini, pindah ke action api
USER_AGENT = "KGMM-student-project/0.1 (knowledge graph course project)"

ENT = Namespace("http://example.org/kgmm/entity/")
WD = Namespace("http://www.wikidata.org/entity/")
WDT = Namespace("http://www.wikidata.org/prop/direct/")

# properti yang diambil, cukup yang berguna untuk entity view dan tanya jawab
PROPS = {
    "P31": "instance of",
    "P17": "country",
    "P159": "headquarters location",
    "P571": "inception",
    "P856": "official website",
    "P452": "industry",
    "P36": "capital",
    "P30": "continent",
    "P297": "ISO 3166-1 alpha-2 code",
    "P1082": "population",
    "P246": "element symbol",
    "P1086": "atomic number",
    "P18": "image",
}
MAX_VALUES = 5  # batasi properti bernilai banyak seperti instance of


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def norm(s: str) -> str:
    """nama dinormalkan jadi kumpulan kata"""
    return " ".join(re.findall(r"[a-z0-9]+", s.lower().replace("'", "")))


def same_name(ours: set[str], theirs: set[str]) -> bool:
    """identik kalau sama persis, atau semua kata nama kita ada di satu nama wikidata,
    misalnya 'CMOC Group' dan 'CMOC Group Limited', 'China' dan 'People's Republic of China'"""
    for a in ours:
        for b in theirs:
            if a.replace(" ", "") == b.replace(" ", ""):
                return True
            if a and set(a.split()) <= set(b.split()):
                return True
    return False


class RateLimited(Exception):
    pass


def sparql(query: str) -> list[dict]:
    for attempt in range(3):
        r = httpx.get(ENDPOINT, params={"query": query, "format": "json"},
                      headers={"User-Agent": USER_AGENT, "Accept": "application/sparql-results+json"}, timeout=90)
        if r.status_code == 429 or r.status_code >= 500:
            retry = r.headers.get("Retry-After", "")
            wait = int(retry) if retry.isdigit() else 30
            if wait > MAX_WAIT:
                raise RateLimited(f"wdqs {r.status_code}, diminta menunggu {wait} detik")
            print(f"  wikidata {r.status_code}, tunggu {wait} detik", flush=True)
            time.sleep(wait)
            continue
        r.raise_for_status()
        return r.json()["results"]["bindings"]
    raise RateLimited("wdqs terus menolak request")


def _uri(v: str) -> dict:
    return {"type": "uri", "value": v}


def _lit(v: str, datatype: str | None = None, lang: str | None = None) -> dict:
    b = {"type": "literal", "value": v}
    if datatype:
        b["datatype"] = datatype
    if lang:
        b["xml:lang"] = lang
    return b


def _entities(ids: list[str], props: str) -> dict:
    out = {}
    for i in range(0, len(ids), 50):
        r = httpx.get(ACTION_API, params={"action": "wbgetentities", "ids": "|".join(ids[i:i + 50]),
                                          "props": props, "languages": "en", "format": "json"},
                      headers={"User-Agent": USER_AGENT}, timeout=60)
        r.raise_for_status()
        out.update(r.json().get("entities", {}))
    return out


def _best(claims: list[dict]) -> list[dict]:
    """sama seperti wdt: di sparql, ambil rank preferred kalau ada, kalau tidak normal"""
    preferred = [c for c in claims if c.get("rank") == "preferred"]
    return preferred or [c for c in claims if c.get("rank") == "normal"]


def _value(snak: dict) -> dict | None:
    if snak.get("snaktype") != "value":
        return None
    dv, dtype = snak["datavalue"], snak.get("datatype")
    v = dv["value"]
    if dv["type"] == "wikibase-entityid":
        return _uri(str(WD) + v["id"])
    if dv["type"] == "time":
        # presisi wikidata: 9 tahun, 10 bulan, 11 hari, bulan/hari bernilai 00 kalau tidak diketahui
        t, precision = v["time"].lstrip("+"), v.get("precision", 11)
        if precision >= 11:
            return _lit(t[:10], str(XSD.date))
        if precision == 10:
            return _lit(t[:7], str(XSD.gYearMonth))
        return _lit(t[:4], str(XSD.gYear))
    if dv["type"] == "quantity":
        return _lit(v["amount"].lstrip("+"), str(XSD.decimal))
    if dtype == "url":
        return _uri(v)
    if dtype == "commonsMedia":
        return _uri("http://commons.wikimedia.org/wiki/Special:FilePath/" + v.replace(" ", "%20"))
    if dv["type"] == "string":
        return _lit(v)
    return None


def fetch_action_api(qids: list[str]) -> dict:
    """fallback kalau wdqs sedang membatasi request, hasilnya dibentuk sama dengan hasil sparql"""
    ents = _entities(qids, "labels|descriptions|aliases|claims")
    names, facts, value_ids = [], [], set()
    for qid, e in ents.items():
        item = _uri(str(WD) + qid)
        base = {"item": item}
        if "en" in e.get("labels", {}):
            base["label"] = _lit(e["labels"]["en"]["value"], lang="en")
        if "en" in e.get("descriptions", {}):
            base["desc"] = _lit(e["descriptions"]["en"]["value"], lang="en")
        names.append(base)
        for a in e.get("aliases", {}).get("en", []):
            names.append(dict(base, alias=_lit(a["value"], lang="en")))
        for prop in PROPS:
            for c in _best(e.get("claims", {}).get(prop, [])):
                value = _value(c["mainsnak"])
                if value:
                    facts.append({"item": item, "prop": _uri(str(WDT) + prop), "value": value})
                    if value["type"] == "uri" and value["value"].startswith(str(WD)):
                        value_ids.add(value["value"].rsplit("/", 1)[-1])
    labels = _entities(sorted(value_ids), "labels")
    for f in facts:
        vid = f["value"]["value"].rsplit("/", 1)[-1]
        if vid in labels and "en" in labels[vid].get("labels", {}):
            f["valueLabel"] = _lit(labels[vid]["labels"]["en"]["value"], lang="en")
    return {"endpoint": ACTION_API, "names": names, "facts": facts}


def fetch(qids: list[str]) -> dict:
    try:
        raw = fetch_sparql(qids)
    except RateLimited as exc:
        print(f"  {exc}, pindah ke wikidata action api", flush=True)
        raw = fetch_action_api(qids)
    raw["fetched"] = time.strftime("%Y-%m-%d")
    return raw


def fetch_sparql(qids: list[str]) -> dict:
    values = " ".join(f"wd:{q}" for q in qids)
    names = sparql(f"""
        PREFIX wd: <http://www.wikidata.org/entity/>
        PREFIX schema: <http://schema.org/>
        PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
        PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
        SELECT ?item ?label ?desc ?alias WHERE {{
          VALUES ?item {{ {values} }}
          OPTIONAL {{ ?item rdfs:label ?label FILTER(LANG(?label) = "en") }}
          OPTIONAL {{ ?item schema:description ?desc FILTER(LANG(?desc) = "en") }}
          OPTIONAL {{ ?item skos:altLabel ?alias FILTER(LANG(?alias) = "en") }}
        }}""")
    props = " ".join(f"wdt:{p}" for p in PROPS)
    facts = sparql(f"""
        PREFIX wd: <http://www.wikidata.org/entity/>
        PREFIX wdt: <http://www.wikidata.org/prop/direct/>
        PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
        SELECT ?item ?prop ?value ?valueLabel WHERE {{
          VALUES ?item {{ {values} }}
          VALUES ?prop {{ {props} }}
          ?item ?prop ?value .
          OPTIONAL {{ ?value rdfs:label ?valueLabel FILTER(LANG(?valueLabel) = "en") }}
        }}""")
    return {"endpoint": ENDPOINT, "names": names, "facts": facts}


def entity_names() -> dict[str, set[str]]:
    """label dan alias kita per entitas, untuk dicocokkan dengan wikidata"""
    names = {}
    for row in read_csv(ROOT / "corpus" / "entities_seed.csv"):
        names[row["entity_id"]] = {norm(row["label"]), norm(row["entity_id"])}
    for row in read_csv(RULES / "aliases.csv"):
        if row["entity_id"] in names and row.get("alt_label"):
            names[row["entity_id"]].add(norm(row["alt_label"]))
    return names


def to_literal(term: dict):
    if term["type"] == "uri":
        return URIRef(term["value"])
    dt = term.get("datatype")
    if dt:
        return Literal(term["value"], datatype=URIRef(dt))
    return Literal(term["value"], lang=term.get("xml:lang"))


def build(raw: dict) -> tuple[Graph, dict]:
    seed = read_csv(ROOT / "corpus" / "entities_seed.csv")
    ours = entity_names()
    by_qid = {row["wikidata_qid"]: row["entity_id"] for row in seed if row["wikidata_qid"]}

    wd_label, wd_desc, wd_names = {}, {}, {}
    for b in raw["names"]:
        qid = b["item"]["value"].rsplit("/", 1)[-1]
        wd_names.setdefault(qid, set())
        if "label" in b:
            wd_label[qid] = b["label"]["value"]
            wd_names[qid].add(norm(b["label"]["value"]))
        elif "alias" in b:
            # beberapa item tidak punya label bahasa inggris, misalnya BYD, pakai alias pertama
            wd_label.setdefault(qid, b["alias"]["value"])
        if "desc" in b:
            wd_desc[qid] = b["desc"]["value"]
        if "alias" in b:
            wd_names[qid].add(norm(b["alias"]["value"]))

    g = Graph()
    for prefix, ns in (("ent", ENT), ("wd", WD), ("wdt", WDT), ("owl", OWL), ("skos", SKOS), ("dcterms", DCTERMS)):
        g.bind(prefix, ns)
    for p, label in PROPS.items():
        g.add((WDT[p], RDFS.label, Literal(label, lang="en")))

    same, close, missing = [], [], []
    for qid, eid in sorted(by_qid.items(), key=lambda kv: kv[1]):
        ent, item = ENT[eid], WD[qid]
        if qid not in wd_label:
            missing.append(eid)
            continue
        g.add((item, RDFS.label, Literal(wd_label[qid], lang="en")))
        if same_name(ours[eid], wd_names[qid]):
            g.add((ent, OWL.sameAs, item))
            same.append(eid)
        else:
            g.add((ent, SKOS.closeMatch, item))
            close.append(f"{eid} ({wd_label[qid]})")
            continue
        g.add((ent, DCTERMS.source, item))
        if qid in wd_desc:
            g.add((ent, DCTERMS.description, Literal(wd_desc[qid], lang="en")))

    counts = {}
    for b in sorted(raw["facts"], key=lambda b: (b["item"]["value"], b["prop"]["value"], b["value"]["value"])):
        qid = b["item"]["value"].rsplit("/", 1)[-1]
        eid = by_qid.get(qid)
        if eid not in same:
            continue
        prop = b["prop"]["value"].rsplit("/", 1)[-1]
        key = (eid, prop)
        if counts.get(key, 0) >= MAX_VALUES:
            continue
        counts[key] = counts.get(key, 0) + 1
        value = to_literal(b["value"])
        g.add((ENT[eid], WDT[prop], value))
        if isinstance(value, URIRef) and str(value).startswith(str(WD)) and "valueLabel" in b:
            g.add((value, RDFS.label, Literal(b["valueLabel"]["value"], lang="en")))

    stats = {"sameAs": len(same), "closeMatch": close, "tidak ditemukan": missing,
             "atribut": sum(counts.values()), "diambil": raw.get("fetched"), "sumber": raw.get("endpoint")}
    return g, stats


def main():
    ap = argparse.ArgumentParser(description="enrichment entitas dari wikidata")
    ap.add_argument("--offline", action="store_true", help="pakai cache, tanpa memanggil wikidata")
    ap.add_argument("--out", type=Path, default=ROOT / "data" / "enrichment.ttl")
    args = ap.parse_args()

    if args.offline:
        if not CACHE.exists():
            raise SystemExit("cache belum ada, jalankan sekali tanpa --offline")
        raw = json.loads(CACHE.read_text(encoding="utf-8"))
    else:
        qids = [r["wikidata_qid"] for r in read_csv(ROOT / "corpus" / "entities_seed.csv") if r["wikidata_qid"]]
        raw = fetch(qids)
        CACHE.write_text(json.dumps(raw, ensure_ascii=False, indent=1), encoding="utf-8")

    g, stats = build(raw)
    g.serialize(args.out, format="turtle")
    print(f"[OK] {args.out.name}: {len(g)} triple")
    for k, v in stats.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    sys.exit(main())
