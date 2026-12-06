"""Entity detail and source evidence, through the shared store in both modes."""
import csv
import re
from pathlib import Path
from urllib.parse import quote

import httpx
from fastapi import APIRouter
from fastapi.responses import FileResponse
from rdflib import URIRef

from app.core import config, store
from app.core.responses import fail, ok

router = APIRouter(prefix="/api/entity", tags=["entity"])
BASE = "http://example.org/kgmm/"
ID = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,199}\Z")


def resource_uri(value: str) -> str:
    for prefix, namespace in (("ent:", "entity/"), ("kgr:", "resource/"),
                              (BASE + "entity/", "entity/"), (BASE + "resource/", "resource/")):
        if value.startswith(prefix):
            local = value[len(prefix):]
            if ID.fullmatch(local):
                return BASE + namespace + local
            break
    else:
        if ID.fullmatch(value):
            return BASE + "entity/" + value
    raise ValueError("ID harus berupa ID lokal, ent:ID, kgr:ID, atau URI proyek yang valid")


def seed_entity(uri: str) -> dict | None:
    if not uri.startswith(BASE + "entity/"):
        return None
    with (config.ROOT / "corpus/entities_seed.csv").open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if BASE + "entity/" + row["entity_id"] == uri:
                return {"label": row["label"], "type": row["type"], "source": "corpus/entities_seed.csv"}
    return None


def file_in(root: Path, relative: str) -> Path | None:
    path = (root / relative).resolve()
    return path if path.is_relative_to(root.resolve()) and path.is_file() else None


@router.get("/assets/{path:path}")
def visual_file(path: str):
    file = file_in(config.ROOT / "assets", path)
    if file is None or file.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
        return fail("Gambar tidak ditemukan; jalankan ekstraksi gambar terlebih dahulu", 404)
    return FileResponse(file)


@router.get("/source/{doc_id}")
def source_pdf(doc_id: str):
    with (config.ROOT / "corpus/manifest.csv").open(encoding="utf-8-sig", newline="") as f:
        doc = next((d for d in csv.DictReader(f) if d["doc_id"] == doc_id), None)
    file = file_in(config.ROOT / "corpus", doc["file"]) if doc else None
    return FileResponse(file, media_type="application/pdf") if file else fail("PDF sumber belum tersedia", 404)


@router.get("/{entity_id:path}")
def entity(entity_id: str):
    try:
        uri = resource_uri(entity_id)
    except ValueError as exc:
        return fail(str(exc), 400)
    term = URIRef(uri).n3()
    try:
        outgoing = store.select(f"SELECT ?predicate ?value WHERE {{ {term} ?predicate ?value }} ORDER BY ?predicate ?value LIMIT 201")
        incoming = store.select(f"SELECT ?subject ?predicate ?label WHERE {{ ?subject ?predicate {term} . OPTIONAL {{ ?subject (rdfs:label|kgmm:title|skos:prefLabel) ?label }} }} ORDER BY ?predicate ?subject LIMIT 201")
        attributes = outgoing["results"]["bindings"]
        connections = incoming["results"]["bindings"]
        seed = seed_entity(uri)
        if not attributes and not connections and not seed:
            return fail("Entitas tidak ditemukan", 404)
        evidence = store.rows(f"""
            SELECT DISTINCT ?asset ?type ?caption ?text ?description ?imagePath ?bbox ?confidence
                   ?docId ?page ?number ?method WHERE {{
              {{ ?asset (kgmm:mentions|kgmm:depicts|kgmm:hasEntity) {term} }}
              UNION {{ ?assertion (kgmm:assertSubject|kgmm:assertObject) {term}; kgmm:evidence ?asset }}
              UNION {{ BIND({term} AS ?asset) ?asset a/rdfs:subClassOf* kgmm:MultimodalAsset }}
              ?asset a ?type .
              OPTIONAL {{ ?asset (kgmm:onPage|(^kgmm:hasRow/kgmm:onPage)) ?pageNode .
                         ?pageNode kgmm:pageNumber ?page; kgmm:pageOf/kgmm:docId ?docId }}
              OPTIONAL {{ ?asset kgmm:caption ?caption }}
              OPTIONAL {{ ?asset kgmm:textContent ?text }}
              OPTIONAL {{ ?asset kgmm:generatedDescription ?description }}
              OPTIONAL {{ ?asset kgmm:imagePath ?imagePath }}
              OPTIONAL {{ ?asset kgmm:bbox ?bbox }}
              OPTIONAL {{ ?asset kgmm:confidence ?confidence }}
              OPTIONAL {{ ?asset kgmm:assetNumber ?number }}
              OPTIONAL {{ ?asset kgmm:extractedBy ?method }}
            }} ORDER BY ?docId ?page ?asset LIMIT 101
        """)
    except (httpx.HTTPError, OSError):
        return fail("Sumber data tidak bisa dihubungi atau dibaca", 503)

    for item in evidence:
        path = item.get("imagePath", "").replace("\\", "/")
        if path.startswith("assets/") and ".." not in path.split("/"):
            item["imageUrl"] = "/api/entity/assets/" + quote(path[7:], safe="/")
        if item.get("docId") and item.get("page"):
            item["sourceUrl"] = f"/api/entity/source/{quote(item['docId'], safe='')}#page={item['page']}"
    labels = [a["value"]["value"] for a in attributes if a["predicate"]["value"] in {
        "http://www.w3.org/2000/01/rdf-schema#label", "http://www.w3.org/2004/02/skos/core#prefLabel", BASE + "ontology#title"}]
    types = [a["value"]["value"] for a in attributes if a["predicate"]["value"] == "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"]
    return ok({"id": uri.rsplit("/", 1)[-1], "uri": uri, "label": labels[0] if labels else (seed or {}).get("label", uri.rsplit("/", 1)[-1]),
               "types": types, "seed": seed, "inGraph": bool(attributes or connections),
               "attributes": attributes[:200], "connections": connections[:200], "evidence": evidence[:100],
               "truncated": {"attributes": len(attributes) > 200, "connections": len(connections) > 200, "evidence": len(evidence) > 100}})
