import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from rdflib import Graph

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.main import app
from app.core import config, store
from app.features.entity.router import file_in

FIXTURE = """
@prefix kgmm: <http://example.org/kgmm/ontology#> .
@prefix kgr: <http://example.org/kgmm/resource/> .
@prefix ent: <http://example.org/kgmm/entity/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ent:China a kgmm:Country ; rdfs:label "China" ; kgmm:locatedIn ent:Asia .
ent:Asia a kgmm:Region ; rdfs:label "Asia" .
kgr:BSET2024 a kgmm:Document ; kgmm:docId "BSET2024" .
kgr:BSET2024_p27 a kgmm:Page ; kgmm:pageNumber 27 ; kgmm:pageOf kgr:BSET2024 .
kgr:figure a kgmm:Chart ; kgmm:depicts ent:China ; kgmm:onPage kgr:BSET2024_p27 ;
    kgmm:caption "Evidence" ; kgmm:imagePath "assets/figures/example.png" .
kgr:chunk a kgmm:TextChunk ; kgmm:onPage kgr:BSET2024_p27 ; kgmm:textContent "A sourced statement." .
kgr:assertion a kgmm:Assertion ; kgmm:assertSubject ent:China ; kgmm:assertObject ent:Asia ; kgmm:evidence kgr:chunk .
kgr:table a kgmm:Table ; kgmm:onPage kgr:BSET2024_p27 ; kgmm:hasRow kgr:row .
kgr:row a kgmm:TableRow ; kgmm:mentions ent:China ; kgmm:textContent "China row" .
"""


class EntityTests(unittest.TestCase):
    def setUp(self):
        self.graph = Graph().parse(ROOT / "ontology/ontology.ttl").parse(data=FIXTURE, format="turtle")
        self.mode = patch.object(config, "STORE_MODE", "memory")
        self.data = patch.object(store, "_graph", self.graph)
        self.mode.start(); self.data.start()
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close(); self.data.stop(); self.mode.stop()

    def test_attributes_connections_visual_assertion_and_row_evidence(self):
        response = self.client.get("/api/entity/China")
        self.assertEqual(response.status_code, 200)
        data = response.json()["data"]
        self.assertTrue(data["inGraph"])
        self.assertEqual(data["label"], "China")
        self.assertTrue(any(a["value"]["value"].endswith("/Asia") for a in data["attributes"]))
        self.assertTrue(any(c["subject"]["value"].endswith("/figure") for c in data["connections"]))
        evidence = {e["asset"].rsplit("/", 1)[-1]: e for e in data["evidence"]}
        self.assertEqual(set(evidence), {"figure", "chunk", "row"})
        self.assertEqual(evidence["figure"]["imageUrl"], "/api/entity/assets/figures/example.png")
        self.assertEqual(evidence["row"]["page"], "27")
        self.assertTrue(evidence["chunk"]["sourceUrl"].endswith("#page=27"))

    def test_asset_can_be_viewed_directly(self):
        data = self.client.get("/api/entity/kgr:figure").json()["data"]
        self.assertEqual(data["evidence"][0]["caption"], "Evidence")

    def test_seed_is_not_presented_as_rdf(self):
        data = self.client.get("/api/entity/Indonesia").json()["data"]
        self.assertFalse(data["inGraph"])
        self.assertEqual(data["seed"]["type"], "Country")
        self.assertEqual(data["evidence"], [])

    def test_prefixed_and_full_uri_inputs(self):
        for entity_id in ("ent:China", "http%3A%2F%2Fexample.org%2Fkgmm%2Fentity%2FChina"):
            with self.subTest(entity_id=entity_id):
                self.assertEqual(self.client.get("/api/entity/" + entity_id).status_code, 200)

    def test_missing_and_injection_inputs(self):
        self.assertEqual(self.client.get("/api/entity/MissingEntity987").status_code, 404)
        for value in ("China%3E%20%3Fs%20%3Fp%20%3Fo", "https%3A%2F%2Fevil.invalid%2Fx", "ent%3A..%2Fsecret"):
            self.assertEqual(self.client.get("/api/entity/" + value).status_code, 400)

    def test_missing_asset_and_path_escape(self):
        self.assertEqual(self.client.get("/api/entity/assets/figures/missing.png").status_code, 404)
        self.assertIsNone(file_in(ROOT / "assets", "../.env.example"))
        self.assertIsNone(file_in(ROOT / "assets", str(ROOT / "README.md")))

    def test_fuseki_uses_identical_query_and_response_contract(self):
        import json
        import httpx

        def remote(url, *, data, **kwargs):
            self.assertTrue(url.endswith("/query"))
            result = self.graph.query(data["query"])
            return httpx.Response(200, json=json.loads(result.serialize(format="json")), request=httpx.Request("POST", url))

        memory = self.client.get("/api/entity/China").json()
        with patch.object(config, "STORE_MODE", "fuseki"), patch.object(store.httpx, "post", side_effect=remote):
            self.assertEqual(self.client.get("/api/entity/China").json(), memory)

    def test_unavailable_store_is_reported(self):
        import httpx
        with patch.object(store, "select", side_effect=httpx.ConnectError("offline")):
            response = self.client.get("/api/entity/China")
            self.assertEqual(response.status_code, 503)
            self.assertFalse(response.json()["ok"])

    def test_frontend_alternative_port_is_allowed(self):
        response = self.client.options("/api/entity/China", headers={
            "Origin": "http://localhost:3001", "Access-Control-Request-Method": "GET"})
        self.assertEqual(response.headers["access-control-allow-origin"], "http://localhost:3001")


if __name__ == "__main__":
    unittest.main()
