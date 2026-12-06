# satu pintu ke triplestore, semua fitur wajib query lewat sini
import json
import httpx
from rdflib import Graph
from . import config

_graph: Graph | None = None


def _memory_graph() -> Graph:
    global _graph
    if _graph is None:
        g = Graph()
        # sample_data.ttl di folder ontology sengaja tidak ikut dimuat
        for f in [config.ONTOLOGY_DIR / "ontology.ttl", *sorted(config.DATA_DIR.glob("*.ttl"))]:
            g.parse(f)
        _graph = g
    return _graph


def reload() -> None:
    global _graph
    _graph = None


def select(query: str, with_prefixes: bool = True) -> dict:
    """jalankan select atau ask, hasil selalu format sparql json results"""
    q = config.PREFIXES + query if with_prefixes else query
    if config.STORE_MODE == "fuseki":
        r = httpx.post(
            f"{config.FUSEKI_URL}/query",
            data={"query": q},
            headers={"Accept": "application/sparql-results+json"},
            timeout=30,
        )
        r.raise_for_status()
        return r.json()
    res = _memory_graph().query(q)
    return json.loads(res.serialize(format="json"))


def rows(query: str) -> list[dict]:
    """versi ringkas, list of dict {var: value}"""
    data = select(query)
    return [{k: v["value"] for k, v in b.items()} for b in data.get("results", {}).get("bindings", [])]


def triple_count() -> int:
    r = rows("SELECT (COUNT(*) AS ?n) WHERE { ?s ?p ?o }")
    return int(r[0]["n"]) if r else 0
