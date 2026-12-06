import sys
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.main import app  # noqa: E402
from app.features.search.router import score_entity, snippet  # noqa: E402


class Scoring(unittest.TestCase):
    def test_order(self):
        self.assertEqual(score_entity("catl", "CATL", "CATL", []), 100)
        self.assertEqual(score_entity("cob", "Cobalt", "cobalt", []), 80)
        self.assertEqual(score_entity("iron", "LFP", "lithium iron phosphate battery", []), 60)
        self.assertEqual(score_entity("x", "NMC", "lithium nickel manganese cobalt oxides", []), 0)
        self.assertEqual(score_entity("", "NMC", "NMC", []), 1)

    def test_snippet_keeps_match(self):
        text = "a " * 200 + "export ban" + " b" * 200
        s = snippet(text, "Export Ban")
        self.assertIn("export ban", s)
        self.assertTrue(s.startswith("...") and s.endswith("..."))


class Endpoint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def get(self, url, status=200):
        r = self.client.get(url)
        self.assertEqual(r.status_code, status, r.text)
        return r.json()

    def test_entity_and_assets(self):
        d = self.get("/api/search?q=cobalt")["data"]
        self.assertEqual(d["entities"][0]["id"], "Cobalt")
        self.assertGreater(d["assetTotal"], 0)
        a = d["assets"][0]
        self.assertIn("cobalt", a["snippet"].lower())
        self.assertIsNotNone(a["docId"])
        self.assertIsNotNone(a["page"])

    def test_alias_search(self):
        d = self.get("/api/search?q=Contemporary%20Amperex")["data"]
        self.assertEqual(d["entities"][0]["id"], "CATL")

    def test_type_filter(self):
        d = self.get("/api/search?q=export&type=Policy")["data"]
        self.assertTrue(d["entities"])
        self.assertTrue(all(e["type"] == "Policy" for e in d["entities"]))
        self.assertEqual(d["assets"], [])

    def test_browse_without_query(self):
        d = self.get("/api/search?limit=5")["data"]
        self.assertEqual(len(d["entities"]), 5)
        counts = [e["mentions"] for e in d["entities"]]
        self.assertEqual(counts, sorted(counts, reverse=True))

    def test_injection_is_literal(self):
        d = self.get('/api/search?q=x%22%20%7D%20%3Fs%20%3Fp%20%3Fo%20.%20%23')["data"]
        self.assertEqual(d["assets"], [])

    def test_validation(self):
        self.assertFalse(self.get("/api/search?q=" + "a" * 101, 400)["ok"])
        self.assertFalse(self.get("/api/search?q=a&type=Bad%20Type", 400)["ok"])
        self.get("/api/search?q=a&limit=999", 422)


if __name__ == "__main__":
    unittest.main()
