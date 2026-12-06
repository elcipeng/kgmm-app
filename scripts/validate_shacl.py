"""Validate integrated RDF. Exit 0=conforms, 1=violations, 2=input/runtime error."""
import argparse
import sys
from pathlib import Path

from pyshacl import validate
from rdflib import BNode, Graph, Literal, Namespace, RDF, RDFS

ROOT = Path(__file__).resolve().parents[1]
SH = Namespace("http://www.w3.org/ns/shacl#")
SHAPE = Namespace("http://example.org/kgmm/shapes#")


def validate_graph(data, *, allow_incomplete=False):
    shapes = Graph().parse(ROOT / "ontology/shapes.ttl")
    if allow_incomplete:
        for name in ("VisualTarget", "EntityTarget", "ExplainedTarget"):
            node = SHAPE[name]
            shapes.set((node, SH.severity, SH.Warning))
            # Missing files may warn, but an explicitly wrong class must fail.
            typed = SHAPE["Typed" + name]
            shapes.add((typed, RDF.type, SH.NodeShape))
            for predicate in shapes.objects(node, SH.targetObjectsOf):
                shapes.add((typed, SH.targetObjectsOf, predicate))
            expected = shapes.value(node, SH['class'])
            constraint = BNode()
            shapes.add((typed, SH.sparql, constraint))
            shapes.add((constraint, SH.message, Literal("Target sudah memiliki tipe RDF yang tidak sesuai.")))
            shapes.add((constraint, SH.select, Literal(f"""
                PREFIX rdfs: <{RDFS}>
                SELECT $this WHERE {{ $this a ?type . FILTER NOT EXISTS {{ $this a/rdfs:subClassOf* <{expected}> }} }}
            """)))
    return validate(data, shacl_graph=shapes,
                    ont_graph=Graph().parse(ROOT / "ontology/ontology.ttl"),
                    inference="none", advanced=True, allow_warnings=allow_incomplete)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "data", help="Folder TTL atau satu file TTL")
    parser.add_argument("--report", type=Path, help="Simpan report SHACL sebagai Turtle")
    parser.add_argument("--allow-incomplete", action="store_true", help="Warning untuk target gambar/entitas yang belum diintegrasikan")
    args = parser.parse_args()
    try:
        files = sorted(args.data.glob("*.ttl")) if args.data.is_dir() else [args.data]
        if not files:
            raise ValueError("Tidak ada file RDF untuk divalidasi")
        data = Graph()
        for file in files:
            data.parse(file)
        conforms, report, detail = validate_graph(data, allow_incomplete=args.allow_incomplete)
        print(detail)
        if not isinstance(report, Graph):
            return 2
        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            report.serialize(args.report, format="turtle")
        warnings = len(list(report.subjects(SH.resultSeverity, SH.Warning)))
        print(f"{'[OK]' if conforms else '[GAGAL]'} {len(files)} file, {len(data)} triple, {warnings} warning")
        if args.allow_incomplete:
            print("Mode integrasi parsial; jalankan tanpa --allow-incomplete sebelum demo final.")
        return 0 if conforms else 1
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
