# query sparql untuk retrieval graphrag (task 15) dan cq berparameter (task 8), pic abid
# semua query dijalankan lewat app.core.store, prefix ditambahkan otomatis oleh store
# placeholder {values} diisi daftar entitas, contoh: ent:CATL ent:Cobalt

ASSET_KINDS = "kgmm:TextChunk kgmm:Table kgmm:TableRow kgmm:Chart kgmm:Diagram kgmm:Image"

# relasi domain antar entitas, dua arah, dipakai untuk jalur multi-hop
DOMAIN_STEP = (
    "(kgmm:investsIn|^kgmm:investsIn|kgmm:operatesIn|^kgmm:operatesIn"
    "|kgmm:producesMineral|^kgmm:producesMineral|kgmm:enactedBy|^kgmm:enactedBy"
    "|kgmm:affects|^kgmm:affects|kgmm:requiresMineral|^kgmm:requiresMineral"
    "|kgmm:isChemistryOf|^kgmm:isChemistryOf)"
)

# ---------- indeks, dimuat sekali lalu disimpan di memori ----------

INDEX_ASSETS = f"""
SELECT ?a ?type ?text ?caption ?desc ?num ?img ?table ?doc ?page ?order WHERE {{
  VALUES ?type {{ {ASSET_KINDS} }}
  ?a a ?type .
  ?a (kgmm:onPage|^kgmm:hasRow/kgmm:onPage) ?p .
  ?p kgmm:pageNumber ?page ; kgmm:pageOf/kgmm:docId ?doc .
  OPTIONAL {{ ?a kgmm:textContent ?text }}
  OPTIONAL {{ ?a kgmm:caption ?caption }}
  OPTIONAL {{ ?a kgmm:generatedDescription ?desc }}
  OPTIONAL {{ ?a kgmm:assetNumber ?num }}
  OPTIONAL {{ ?a kgmm:imagePath ?img }}
  OPTIONAL {{ ?table kgmm:hasRow ?a }}
  OPTIONAL {{ ?a kgmm:readingOrder ?order }}
}}
"""

INDEX_LEGENDS = """
SELECT ?a (GROUP_CONCAT(DISTINCT ?l; separator=" | ") AS ?labels) WHERE {
  ?a kgmm:legendLabel ?l .
} GROUP BY ?a
"""

INDEX_ENTITIES = """
SELECT ?e ?type ?label ?alt ?desc ?wd WHERE {
  ?e a ?type .
  ?type rdfs:subClassOf* kgmm:DomainEntity .
  FILTER(STRSTARTS(STR(?e), STR(ent:)) && STRSTARTS(STR(?type), STR(kgmm:)))
  OPTIONAL { ?e rdfs:label ?label }
  OPTIONAL { ?e skos:altLabel ?alt }
  OPTIONAL { ?e <http://purl.org/dc/terms/description> ?desc }
  OPTIONAL { ?e owl:sameAs ?wd . FILTER(STRSTARTS(STR(?wd), STR(wd:))) }
}
"""

INDEX_MENTION_COUNTS = """
SELECT ?e (COUNT(DISTINCT ?a) AS ?n) WHERE { ?a kgmm:mentions|kgmm:depicts ?e } GROUP BY ?e
"""

# ---------- ekspansi subgraf per pertanyaan ----------

# hop 1, aset yang menyebut (teks/tabel) atau menggambarkan (visual) entitas pertanyaan
HOP_ASSETS = """
SELECT ?a ?e ?rel WHERE {{
  VALUES ?e {{ {values} }}
  VALUES ?rel {{ kgmm:mentions kgmm:depicts }}
  ?a ?rel ?e .
}}
"""

# hop 2, gambar atau tabel yang dirujuk / dijelaskan oleh aset hop 1
HOP_REFERENCES = """
SELECT DISTINCT ?src ?rel ?tgt ?method WHERE {{
  VALUES ?e {{ {values} }}
  ?src kgmm:mentions ?e .
  {{ ?src kgmm:refersToFigure ?tgt . BIND(kgmm:refersToFigure AS ?rel) }}
  UNION {{ ?src kgmm:refersToTable ?tgt . BIND(kgmm:refersToTable AS ?rel) }}
  UNION {{ ?src kgmm:explains ?tgt . BIND(kgmm:explains AS ?rel) }}
  OPTIONAL {{
    ?l kgmm:linkSource ?src ; kgmm:linkTarget ?tgt ; kgmm:linkMethod ?m .
    BIND(STRAFTER(STR(?m), "#") AS ?method)
  }}
}}
"""

# entitas yang terjangkau 1 atau 2 langkah lewat relasi domain (property path)
HOP_DOMAIN_NEIGHBOURS = f"""
SELECT DISTINCT ?e ?n WHERE {{{{
  VALUES ?e {{{{ {{values}} }}}}
  ?e {DOMAIN_STEP}/{DOMAIN_STEP}? ?n .
  FILTER(STRSTARTS(STR(?n), STR(ent:)) && ?n != ?e)
}}}}
"""

# fakta domain (bukan kookurensi) yang subjek atau objeknya ada di himpunan entitas, beserta buktinya
DOMAIN_FACTS = """
SELECT ?asrt ?s ?p ?o ?ev ?quote WHERE {{
  VALUES ?x {{ {values} }}
  {{ ?asrt kgmm:assertSubject ?x }} UNION {{ ?asrt kgmm:assertObject ?x }}
  ?asrt kgmm:assertPredicate ?p .
  FILTER(?p != kgmm:coOccursWith)
  ?asrt kgmm:assertSubject ?s ; kgmm:assertObject ?o .
  OPTIONAL {{ ?asrt kgmm:evidence ?ev }}
  OPTIONAL {{ ?asrt kgmm:quote ?quote }}
}}
"""

# kookurensi, berapa aset bukti yang memuat pasangan entitas
CO_OCCURRENCE = """
SELECT ?e ?other (COUNT(DISTINCT ?ev) AS ?n) WHERE {{
  VALUES ?e {{ {values} }}
  ?asrt kgmm:assertPredicate kgmm:coOccursWith ;
        kgmm:assertSubject|kgmm:assertObject ?e ;
        kgmm:assertSubject|kgmm:assertObject ?other ;
        kgmm:evidence ?ev .
  FILTER(?other != ?e)
}} GROUP BY ?e ?other ORDER BY ?e DESC(?n)
"""


def values_clause(entity_ids: list[str]) -> str:
    """ubah daftar id entitas menjadi isi VALUES, id sudah dibatasi karakter aman oleh linker"""
    return " ".join(f"ent:{e}" for e in entity_ids)


def fill(template: str, entity_ids: list[str]) -> str:
    return template.format(values=values_clause(entity_ids))
