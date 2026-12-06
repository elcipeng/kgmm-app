import sys
import unittest
from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF, RDFS, XSD

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from validate_shacl import validate_graph

K = Namespace("http://example.org/kgmm/ontology#")
R = Namespace("http://example.org/kgmm/resource/")
E = Namespace("http://example.org/kgmm/entity/")

VALID = """
@prefix kgmm: <http://example.org/kgmm/ontology#> .
@prefix kgr: <http://example.org/kgmm/resource/> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
kgr:doc a kgmm:Document ; kgmm:docId "doc" ; kgmm:title "Report" ; kgmm:contains kgr:page, kgr:chart .
kgr:page a kgmm:Page ; kgmm:pageNumber "1"^^xsd:positiveInteger ; kgmm:pageOf kgr:doc .
kgr:chart a kgmm:Chart ; kgmm:onPage kgr:page ; kgmm:caption "Original title" ;
 kgmm:generatedDescription "Description based on image" ; kgmm:extractedBy kgmm:VLM ;
 kgmm:confidence "0.8"^^xsd:decimal ; kgmm:isNumbered false ;
 kgmm:imagePath "assets/figures/chart.png" ; kgmm:bbox "10,20,100,200" .
"""


class ShaclTests(unittest.TestCase):
    def graph(self):
        return Graph().parse(data=VALID, format="turtle")

    def test_valid_data(self):
        conforms, _, report = validate_graph(self.graph())
        self.assertTrue(conforms, report)

    def test_required_fields_ranges_and_disjoint_classes(self):
        mutations = [
            lambda g: g.remove((R.chart, K.onPage, None)),
            lambda g: g.set((R.chart, K.confidence, Literal("1.1", datatype=XSD.decimal))),
            lambda g: g.remove((R.doc, K.contains, R.chart)),
            lambda g: g.add((R.chart, RDF.type, K.Table)),
            lambda g: g.set((R.chart, K.isNumbered, Literal(True))),
            lambda g: g.set((R.chart, K.imagePath, Literal("assets/../secret.png"))),
            lambda g: g.set((R.chart, K.bbox, Literal("100,200,10,20"))),
        ]
        for mutate in mutations:
            with self.subTest(mutation=mutate):
                graph = self.graph(); mutate(graph)
                conforms, _, report = validate_graph(graph)
                self.assertFalse(conforms, report)

    def test_missing_entity_is_explicit_warning_only_in_partial_mode(self):
        graph = self.graph(); graph.add((R.chart, K.depicts, E.China))
        self.assertFalse(validate_graph(graph)[0])
        self.assertTrue(validate_graph(graph, allow_incomplete=True)[0])

    def test_partial_mode_still_rejects_an_explicitly_wrong_target_class(self):
        graph = self.graph()
        graph.add((R.chart, K.depicts, E.China))
        graph.add((E.China, RDF.type, K.Document))
        self.assertFalse(validate_graph(graph, allow_incomplete=True)[0])

    def test_domain_relation_rejects_a_country_in_organization_position(self):
        graph = self.graph()
        for entity in (E.China, E.Indonesia):
            graph.add((entity, RDF.type, K.Country))
            graph.add((entity, RDFS.label, Literal(str(entity).rsplit('/', 1)[-1])))
        graph.add((E.China, K.investsIn, E.Indonesia))
        self.assertFalse(validate_graph(graph)[0])

    def test_disjoint_domain_classes_are_rejected(self):
        graph = self.graph()
        graph.add((E.China, RDF.type, K.Country))
        graph.add((E.China, RDF.type, K.Mineral))
        graph.add((E.China, RDFS.label, Literal("China")))
        self.assertFalse(validate_graph(graph)[0])


if __name__ == "__main__":
    unittest.main()
