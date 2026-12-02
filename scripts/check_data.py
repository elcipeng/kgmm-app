# cek semua .ttl bisa di-parse, class dan property yang dipakai ada di ontologi, dan uri pakai namespace yang benar
import sys
from pathlib import Path
from rdflib import Graph, RDF, RDFS, OWL, URIRef

ROOT = Path(__file__).resolve().parents[1]
KGMM = "http://example.org/kgmm/ontology#"
ALLOWED = ("http://example.org/kgmm/", "http://www.wikidata.org/")

onto = Graph().parse(ROOT / "ontology" / "ontology.ttl")
terms = {str(s) for s in onto.subjects() if isinstance(s, URIRef) and str(s).startswith(KGMM)}

errors = 0
for f in sorted((ROOT / "data").glob("*.ttl")):
    try:
        g = Graph().parse(f)
    except Exception as e:
        print(f"[GAGAL PARSE] {f.name}: {e}")
        errors += 1
        continue
    unknown = set()
    for s, p, o in g:
        for t in (p, o if p == RDF.type else None):
            if t is not None and str(t).startswith(KGMM) and str(t) not in terms:
                unknown.add(str(t))
        if isinstance(s, URIRef) and not str(s).startswith(ALLOWED):
            print(f"[NAMESPACE] {f.name}: subjek di luar namespace proyek {s}")
            errors += 1
    for t in sorted(unknown):
        print(f"[TIDAK ADA DI ONTOLOGI] {f.name}: {t}")
        errors += 1
    print(f"[OK] {f.name}: {len(g)} triple" if not unknown else f"[CEK] {f.name}")

sys.exit(1 if errors else 0)
