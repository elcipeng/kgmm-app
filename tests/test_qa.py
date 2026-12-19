# test task 15 (retrieval graphrag) dan task 16 (chat qa), pic abid
# tidak memanggil gemini api, jalur llm diuji dengan respons tiruan
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

import httpx
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.core import store  # noqa: E402
from app.features.qa import llm  # noqa: E402
from app.features.qa import router as qa_router  # noqa: E402
from app.features.qa.retrieval import KGR, detect_intent, get_index, retrieve  # noqa: E402
from app.main import app  # noqa: E402

CQ4 = "CATL berinvestasi di produsen kobalt mana, dan kebijakan apa yang memengaruhi harga kobalt?"


class Linking(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.linker = get_index().linker

    def ids(self, q):
        return [link.id for link in self.linker.link(q)]

    def test_indonesian_synonyms(self):
        self.assertIn("Cobalt", self.ids("harga kobalt naik"))
        self.assertIn("Nickel", self.ids("permintaan nikel"))
        self.assertIn("SodiumIon", self.ids("baterai natrium-ion"))

    def test_longest_phrase_wins(self):
        ids = self.ids("lithium iron phosphate battery share")
        self.assertIn("LFP", ids)
        self.assertNotIn("Lithium", ids)

    def test_acronym_is_case_sensitive(self):
        self.assertIn("DRCongo", self.ids("investasi di DRC"))
        self.assertNotIn("UnitedStates", self.ids("tell us about cobalt"))

    def test_typo_fuzzy(self):
        links = self.linker.link("harga cobaltt")
        self.assertEqual([(l.id, l.method) for l in links], [("Cobalt", "fuzzy")])

    def test_no_entity(self):
        self.assertEqual(self.ids("apa kabar hari ini"), [])


class Retrieval(unittest.TestCase):
    def test_intent(self):
        i = detect_intent("Di Table 2.1 visual mana yang muncul bersama CATL di GEVO?")
        self.assertTrue(i.visual and i.table and i.cooccurrence)
        self.assertIn(("Table", "2.1"), i.numbered)
        self.assertEqual(i.docs, {"GEVO2026"})

    def test_multihop_facts_with_evidence(self):
        r = retrieve(CQ4)
        self.assertEqual([l.id for l in r.links], ["CATL", "Cobalt"])
        facts = {ev.id for ev in r.evidence if ev.kind == "Fact"}
        self.assertIn("asrt_CATL_investsIn_CMOC", facts)
        pages = {(ev.doc, ev.page) for ev in r.evidence}
        self.assertTrue({("BSET2024", 64), ("GCMO2026", 156)} <= pages)
        names = [q["name"] for q in r.queries]
        self.assertIn("multihop_relasi_domain", names)

    def test_every_citation_points_to_real_asset(self):
        for q in ("Elemen visual mana yang menggambarkan baterai LFP?", CQ4,
                  "Di Table 2.1 siapa yang menargetkan 100% penjualan LDV 2035?"):
            r = retrieve(q)
            self.assertTrue(r.evidence)
            self.assertLessEqual(len(r.evidence), 14)
            for ev in r.evidence:
                self.assertTrue(ev.blocks and all(b.strip() for b in ev.blocks))
                if ev.asset:
                    ask = store.select(f"ASK {{ <{KGR}{ev.asset.id}> ?p ?o }}")
                    self.assertTrue(ask["boolean"], ev.asset.id)
                    self.assertTrue(ev.doc and ev.page > 0)

    def test_visual_question_returns_visuals(self):
        r = retrieve("Elemen visual mana yang menggambarkan baterai LFP?")
        ids = {ev.id for ev in r.evidence}
        self.assertIn("BSET2024_FIGURE_1.6", ids)
        self.assertGreaterEqual(sum(ev.kind == "Chart" for ev in r.evidence), 3)

    def test_ai_description_is_labelled(self):
        r = retrieve("Elemen visual mana yang menggambarkan baterai LFP?")
        for ev in r.evidence:
            for b in ev.blocks:
                if "VLM" in b:
                    self.assertTrue(b.startswith("Deskripsi buatan AI"))

    def test_explicit_table_reference(self):
        r = retrieve("Di Table 2.1 siapa yang menargetkan 100% penjualan LDV 2035?")
        self.assertIn("2.1", r.evidence[0].title)


def gemini(segments, status=200, finish="STOP"):
    payload = {"candidates": [{"finishReason": finish, "content": {"parts": [{"text": json.dumps({"segments": segments})}]}}],
               "modelVersion": "gemini-uji", "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 5}}
    return httpx.Response(status, json=payload)


@mock.patch.dict("os.environ", {"GEMINI_API_KEY": "kunci-uji"})
class Llm(unittest.TestCase):
    def test_request_and_citations(self):
        ev = retrieve(CQ4).evidence
        resp = gemini([{"text": "CATL membeli saham CMOC.", "citations": ["1.1", "99.1", "1.99", "ngawur", "1.1"]},
                       {"text": "Lanjut", "citations": []}])
        with mock.patch.object(llm.httpx, "post", return_value=resp) as post:
            out = llm.ask(CQ4, ev)
        self.assertEqual(out.segments[0]["citations"],
                         [{"n": 1, "citedText": ev[0].blocks[0], "startBlock": 0, "endBlock": 1}])
        self.assertEqual(out.segments[1]["text"], " Lanjut")
        self.assertNotIn("kunci-uji", post.call_args.args[0])
        self.assertEqual(post.call_args.kwargs["headers"]["x-goog-api-key"], "kunci-uji")
        self.assertIn("[1.1]", post.call_args.kwargs["json"]["contents"][-1]["parts"][0]["text"])

    def test_failures_become_unavailable(self):
        ev = retrieve(CQ4).evidence
        for resp in (gemini([], status=429), gemini([], finish="SAFETY"), gemini([]),
                     httpx.Response(200, json={"candidates": []}), httpx.Response(200, text="rusak")):
            with mock.patch.object(llm.httpx, "post", return_value=resp), self.assertRaises(llm.LlmUnavailable):
                llm.ask(CQ4, ev)
        with mock.patch.object(llm.httpx, "post", side_effect=httpx.ConnectError("x")), \
             self.assertRaises(llm.LlmUnavailable):
            llm.ask(CQ4, ev)

    def test_history_alternates_and_ends_with_user(self):
        hist = [{"role": "assistant", "content": "halo"}, {"role": "user", "content": "a"},
                {"role": "assistant", "content": "b"}, {"role": "user", "content": "sisa"}]
        self.assertEqual([m["role"] for m in llm.build_contents("q", [], hist)], ["user", "model", "user"])


class Api(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_extractive_answer_with_citations(self):
        r = self.client.post("/api/qa", json={"question": CQ4, "useLlm": False})
        self.assertEqual(r.status_code, 200)
        d = r.json()["data"]
        self.assertEqual(d["mode"], "extractive")
        n = len(d["citations"])
        cited = [c["n"] for s in d["answer"]["segments"] for c in s["citations"]]
        self.assertTrue(cited and all(1 <= x <= n for x in cited))
        self.assertTrue(any(c["cited"] for c in d["citations"]))
        self.assertTrue(d["subgraph"]["nodes"] and d["subgraph"]["edges"])
        card = next(c for c in d["citations"] if c["kind"] == "TextChunk")
        self.assertRegex(card["sourceUrl"], r"^/api/entity/source/[A-Z0-9]+#page=\d+$")

    def test_llm_failure_falls_back(self):
        with mock.patch.object(qa_router.llm, "enabled", return_value=True), \
             mock.patch.object(qa_router.llm, "ask", side_effect=llm.LlmUnavailable("uji")):
            d = self.client.post("/api/qa", json={"question": CQ4}).json()["data"]
        self.assertEqual(d["mode"], "extractive")
        self.assertIn("uji", d["warning"])

    def test_validation(self):
        self.assertEqual(self.client.post("/api/qa", json={"question": "  "}).status_code, 400)
        self.assertEqual(self.client.post("/api/qa", json={"question": "x" * 501}).status_code, 400)
        self.assertEqual(self.client.post("/api/qa", json={}).status_code, 422)

    def test_retrieve_examples_status(self):
        d = self.client.post("/api/qa/retrieve", json={"question": "harga lithium"}).json()["data"]
        self.assertTrue(d["citations"] and d["queries"])
        self.assertGreaterEqual(len(self.client.get("/api/qa/examples").json()["data"]), 5)
        self.assertIn("llmEnabled", self.client.get("/api/qa/status").json()["data"])


if __name__ == "__main__":
    unittest.main()
