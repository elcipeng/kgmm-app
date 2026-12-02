# cek ontologi, parse, reasoning owl rl, jalankan query cq, cek disjoint
import glob, os
from rdflib import Graph, Namespace, RDF, RDFS, OWL
import owlrl
base=os.path.dirname(os.path.abspath(__file__))
def load():
    g=Graph(); g.parse(f"{base}/ontology.ttl"); g.parse(f"{base}/../data/sample.ttl"); return g
def short(x): return None if x is None else str(x).split('/')[-1].split('#')[-1]
for mode in ["tanpa reasoning","dengan OWL RL"]:
    g=load()
    if mode!="tanpa reasoning": owlrl.DeductiveClosure(owlrl.OWLRL_Semantics).expand(g)
    print(f"\n===== {mode}, {len(g)} triples")
    for q in sorted(glob.glob(f"{base}/queries/*.rq")):
        rows=list(g.query(open(q).read()))
        print("##", os.path.basename(q), len(rows))
        for r in rows: print("   ", [short(x) for x in r])
K=Namespace("http://example.org/kgmm/ontology#")
# cek disjoint manual
for d in g.subjects(RDF.type, OWL.AllDisjointClasses):
    from rdflib.collection import Collection
    m=list(Collection(g, g.value(d, OWL.members)))
    for i in range(len(m)):
        for j in range(i+1,len(m)):
            both=set(g.subjects(RDF.type,m[i]))&set(g.subjects(RDF.type,m[j]))
            if both: print("DISJOINT VIOLATION", short(m[i]), short(m[j]), [short(x) for x in both])
E=Namespace("http://example.org/kgmm/entity/")
print("containsEntity cobalt:", sorted(short(s) for s in g.subjects(K.containsEntity, E.Cobalt)))
print("ok")
