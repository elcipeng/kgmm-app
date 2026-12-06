import json
import sys
import unittest
from pathlib import Path

from rdflib import Graph, Namespace, RDF
from rdflib.namespace import OWL, SKOS

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import extract_entities as ex  # noqa: E402
import enrich_wikidata as en  # noqa: E402

KGMM = Namespace("http://example.org/kgmm/ontology#")
ENT = Namespace("http://example.org/kgmm/entity/")


class AliasMatching(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.matchers = ex.build_matchers(ex.load_entities())

    def ids(self, text):
        return [eid for _, _, eid in ex.find_entities(text, self.matchers)]

    def test_longest_match_wins(self):
        self.assertEqual(self.ids("lithium-ion batteries"), ["LithiumIon"])
        self.assertEqual(self.ids("lithium iron phosphate (LFP)"), ["LFP", "LFP"])
        self.assertEqual(self.ids("battery electric vehicles"), ["BEV"])

    def test_case_and_word_boundary(self):
        self.assertEqual(self.ids("cars are affordable"), [])
        self.assertEqual(self.ids("Ford and Tesla"), ["Ford", "Tesla"])
        self.assertEqual(self.ids("USD 100"), [])
        self.assertEqual(self.ids("the US market"), ["UnitedStates"])

    def test_pdf_hyphen_variants(self):
        self.assertEqual(self.ids("sodium\u2011ion cells"), ["SodiumIon"])

    def test_aliases_point_to_known_entities(self):
        entities = ex.load_entities()
        for row in ex.read_csv(ex.RULES / "aliases.csv"):
            self.assertIn(row["entity_id"], entities)
            self.assertIn(row["case"], {"cs", "ci"})


class Assertions(unittest.TestCase):
    def test_curated_assertions_are_valid(self):
        entities = ex.load_entities()
        src = ex.load_sources(ROOT / "data")
        errors = ex.check_assertions(ex.read_csv(ex.RULES / "assertions.csv"), entities, src, ex.collect_texts(src))
        self.assertEqual(errors, [])

    def test_fake_quote_is_rejected(self):
        entities = ex.load_entities()
        src = ex.load_sources(ROOT / "data")
        row = {"subject": "CATL", "predicate": "investsIn", "object": "CMOC",
               "evidence": "BSET2024_p64_T3", "quote": "CATL bought all of CMOC"}
        self.assertTrue(ex.check_assertions([row], entities, src, ex.collect_texts(src)))

    def test_domain_range_is_checked(self):
        entities = ex.load_entities()
        src = ex.load_sources(ROOT / "data")
        row = {"subject": "Cobalt", "predicate": "investsIn", "object": "CMOC",
               "evidence": "BSET2024_p64_T3", "quote": "CMOC"}
        errors = ex.check_assertions([row], entities, src, ex.collect_texts(src))
        self.assertTrue(any("domain" in e for e in errors))


class EntityFile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g = Graph().parse(ROOT / "data" / "entity.ttl")

    def test_every_mentioned_entity_is_typed(self):
        for o in set(self.g.objects(None, KGMM.mentions)):
            self.assertTrue(list(self.g.objects(o, RDF.type)), o)

    def test_cooccurrence_not_reflexive_and_has_evidence(self):
        for s, o in self.g.subject_objects(KGMM.coOccursWith):
            self.assertNotEqual(s, o)
        for a in self.g.subjects(RDF.type, KGMM.Assertion):
            self.assertTrue(list(self.g.objects(a, KGMM.evidence)), a)
            ev_types = {t for e in self.g.objects(a, KGMM.evidence) for t in self.g.objects(e, RDF.type)}
            self.assertNotIn(KGMM.TableRow, ev_types)

    def test_cq4_chain_present(self):
        g = self.g
        self.assertIn((ENT.CATL, KGMM.investsIn, ENT.CMOC), g)
        self.assertIn((ENT.CMOC, KGMM.operatesIn, ENT.DRCongo), g)
        self.assertIn((ENT.DRC_CobaltExportBan, KGMM.affects, ENT.Cobalt), g)


class Enrichment(unittest.TestCase):
    RAW = {
        "fetched": "2026-12-06",
        "names": [
            {"item": {"type": "uri", "value": "http://www.wikidata.org/entity/Q18653563"},
             "label": {"type": "literal", "value": "Contemporary Amperex Technology", "xml:lang": "en"},
             "alias": {"type": "literal", "value": "CATL", "xml:lang": "en"}},
            {"item": {"type": "uri", "value": "http://www.wikidata.org/entity/Q744"},
             "label": {"type": "literal", "value": "something else", "xml:lang": "en"}},
        ],
        "facts": [
            {"item": {"type": "uri", "value": "http://www.wikidata.org/entity/Q18653563"},
             "prop": {"type": "uri", "value": "http://www.wikidata.org/prop/direct/P17"},
             "value": {"type": "uri", "value": "http://www.wikidata.org/entity/Q148"},
             "valueLabel": {"type": "literal", "value": "People's Republic of China", "xml:lang": "en"}},
            {"item": {"type": "uri", "value": "http://www.wikidata.org/entity/Q744"},
             "prop": {"type": "uri", "value": "http://www.wikidata.org/prop/direct/P246"},
             "value": {"type": "literal", "value": "Ni"}},
        ],
    }

    def test_sameas_only_when_names_match(self):
        g, stats = en.build(self.RAW)
        self.assertIn((ENT.CATL, OWL.sameAs, en.WD.Q18653563), g)
        self.assertIn((ENT.Nickel, SKOS.closeMatch, en.WD.Q744), g)
        self.assertNotIn((ENT.Nickel, OWL.sameAs, en.WD.Q744), g)

    def test_attributes_only_copied_for_sameas(self):
        g, _ = en.build(self.RAW)
        self.assertIn((ENT.CATL, en.WDT.P17, en.WD.Q148), g)
        self.assertFalse(list(g.objects(ENT.Nickel, en.WDT.P246)))

    @unittest.skipUnless(en.CACHE.exists(), "cache wikidata belum ada")
    def test_cache_builds(self):
        g, stats = en.build(json.loads(en.CACHE.read_text(encoding="utf-8")))
        self.assertGreater(stats["sameAs"], 30)


if __name__ == "__main__":
    unittest.main()
