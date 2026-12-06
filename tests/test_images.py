import sys
import unittest
from pathlib import Path

from rdflib import Graph, Namespace, RDF

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from extract_images import build_rdf, validate_annotation, visual_bbox

K = Namespace("http://example.org/kgmm/ontology#")
R = Namespace("http://example.org/kgmm/resource/")


class ImageTests(unittest.TestCase):
    def setUp(self):
        self.asset = {"asset_id": "DOC_FIGURE_1.1", "doc_id": "DOC", "pdf_page": "1", "number": "1.1",
                      "title_first_line": "Source caption", "bbox": "10,20,100,200", "imagePath": "assets/figures/DOC_FIGURE_1.1.png", "image_sha256": "abc"}
        self.annotation = {"kind": "Chart", "description": "Description from image", "labels": ["China"], "entity_ids": ["China"], "confidence": 0.85, "image_sha256": "abc"}

    def test_rejects_stale_cache_hallucinated_id_and_invalid_confidence(self):
        for edit in ({"image_sha256": "stale"}, {"entity_ids": ["Invented"]}, {"kind": "Table"},
                     {"confidence": float("nan")}, {"confidence": True}, {"confidence": 1.1}, {"labels": "China"}):
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                validate_annotation({**self.annotation, **edit}, self.asset, {"China": "China"})

    def test_original_and_generated_caption_stay_separate_and_reference_is_preserved(self):
        structure = Graph().parse(data='''@prefix k: <http://example.org/kgmm/ontology#> .
          @prefix r: <http://example.org/kgmm/resource/> . r:DOC_p1 k:pageOf r:DOC .''', format="turtle")
        text = Graph().parse(data='''@prefix k: <http://example.org/kgmm/ontology#> .
          @prefix r: <http://example.org/kgmm/resource/> . r:chunk k:refersToFigure r:DOC_FIGURE_1.1 .''', format="turtle")
        g = build_rdf([self.asset], {"items": {self.asset["asset_id"]: self.annotation}}, {"China": "China"}, text, structure)
        self.assertEqual(str(g.value(R["DOC_FIGURE_1.1"], K.caption)), "Source caption")
        self.assertEqual(str(g.value(R["DOC_FIGURE_1.1"], K.generatedDescription)), "Description from image")
        self.assertIn((R.chunk, K.explains, R["DOC_FIGURE_1.1"]), g)
        self.assertIn((R.chunk, K.refersToFigure, R["DOC_FIGURE_1.1"]), g)
        self.assertIn((R["link_chunk__DOC_FIGURE_1.1"], K.linkMethod, K.ExplicitReference), g)

    def test_pdf_crop_coordinates_are_kept_in_media_box_space(self):
        class Page:
            width = 595.32
            height = 841.92
            cropbox = (70.86, 94.96, 524.45, 746.96)

            def extract_text_lines(self):
                return [{"text": "Figure 1.1 Title", "top": 231, "bottom": 241, "chars": []},
                        {"text": "Notes: source", "top": 465, "bottom": 474, "chars": []}]

        self.assertEqual(visual_bbox(Page(), {**self.asset, "bbox": ""}), [70.86, 227, 524.45, 465])


if __name__ == "__main__":
    unittest.main()
