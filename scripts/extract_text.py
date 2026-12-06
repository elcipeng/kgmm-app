# task 5, ekstraksi struktur dokumen, teks, dan tabel bernomor ke rdf
# input  corpus/manifest.csv, corpus/numbered_assets.csv, corpus/pdf/*.pdf
# output data/structure.ttl (document, chapter, page) dan data/text.ttl (textchunk, table, tablerow, link)
import argparse
import csv
import re
from collections import Counter, defaultdict
from pathlib import Path

from pypdf import PdfReader
from rdflib import Graph, Literal, Namespace, RDF, RDFS, XSD

ROOT = Path(__file__).resolve().parents[1]
KGMM = Namespace("http://example.org/kgmm/ontology#")
KGR = Namespace("http://example.org/kgmm/resource/")
CORPUS = Namespace("http://example.org/kgmm/corpus/")

CHUNK_CHARS = 900

# header dan footer halaman per dokumen
CHAPTER_PATTERNS = [
    re.compile(r"^Chapter (\d+) \| (.+?)\s+\d+$"),                      # bset, halaman ganjil
    re.compile(r"^Global EV Outlook 2026 Chapter (\d+)\. (.+)$"),        # gevo
    re.compile(r"^(\d+)\. (Outlook for key minerals|[A-Z][a-z].{5,60})$"),  # gcmo
]
NOISE = re.compile(
    r"^(\d+|IEA\. CC BY 4\.0\.|PAGE \| \d+|\d+ International Energy Agency \|.*|"
    r"Global Critical Minerals Outlook 2026|Global EV Outlook 2026.*|Chapter \d+ \|.*)$"
)
CAPTION = re.compile(r"^(Figure|Table)\s+(\d+)\s*\.\s*(\d+)\s*(?:⊳|\.)?\s+([A-Z].*)$")
# tabel yang nilainya berupa titik warna, teks yang terbaca hanya label baris dan kolom
DOT_TABLES = {"BSET2024_TABLE_1.2", "BSET2024_TABLE_1.4", "BSET2024_TABLE_1.5"}
FIG_META = re.compile(r"^(Notes?|Sources?)\s*:")
REF = re.compile(r"\b(Figure|Table)s?\s+(\d+)\s*\.\s*(\d+)")


def parse_pages(spec):
    pages = []
    for part in spec.split(","):
        a, _, b = part.partition("-")
        pages += range(int(a), int(b or a) + 1)
    return pages


def fix_spacing(text):
    text = re.sub(r"(\w) ?- ?(\w)", r"\1-\2", text)
    text = re.sub(r"\( ", "(", text)
    text = re.sub(r" ([.,;:)])", r"\1", text)
    return re.sub(r"\s+", " ", text).strip()


def is_prose(line):
    words = line.split()
    alpha = sum(c.isalpha() for c in line)
    return len(words) >= 4 and alpha / max(len(line), 1) > 0.6


def detect_chapter(lines):
    for line in lines[:6]:
        for pat in CHAPTER_PATTERNS:
            m = pat.match(line)
            if m:
                return m.group(1), m.group(2).strip()
    return None


def split_chunks(text, limit=CHUNK_CHARS):
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z(])", text)
    chunks, cur = [], ""
    for s in sentences:
        if cur and len(cur) + len(s) > limit:
            chunks.append(cur.strip())
            cur = ""
        cur += " " + s
    if cur.strip():
        chunks.append(cur.strip())
    return chunks


def table_region(lines, number):
    """ambil baris tabel dari caption sampai notes, source, atau watermark"""
    start = None
    for i, line in enumerate(lines):
        m = CAPTION.match(line)
        if m and m.group(1) == "Table" and f"{m.group(2)}.{m.group(3)}" == number:
            start = i
            break
    if start is None:
        return None, []
    rows = []
    end = start + 1
    for end in range(start + 1, len(lines)):
        line = lines[end]
        if FIG_META.match(line) or line.startswith("IEA. CC BY"):
            break
        if line and not NOISE.match(line):
            rows.append(line)
    return (start, end), rows


def main(corpus_dir, out_dir):
    manifest = list(csv.DictReader(open(corpus_dir / "manifest.csv", encoding="utf-8-sig")))
    assets = list(csv.DictReader(open(corpus_dir / "numbered_assets.csv", encoding="utf-8-sig")))
    asset_ids = {a["asset_id"] for a in assets}
    tables_by_page = defaultdict(list)
    for a in assets:
        if a["kind"] == "Table":
            tables_by_page[(a["doc_id"], int(a["pdf_page"]))].append(a)

    s = Graph()
    t = Graph()
    for g in (s, t):
        g.bind("kgmm", KGMM)
        g.bind("kgr", KGR)
        g.bind("corpus", CORPUS)

    stats = Counter()
    unresolved = []

    for doc in manifest:
        doc_id = doc["doc_id"]
        doc_uri = KGR[doc_id]
        s.add((doc_uri, RDF.type, KGMM.Document))
        s.add((doc_uri, KGMM.docId, Literal(doc_id)))
        s.add((doc_uri, KGMM.title, Literal(doc["title"])))
        s.add((doc_uri, KGMM.catalogRecord, CORPUS[doc_id]))

        reader = PdfReader(corpus_dir / doc["file"])
        pages = parse_pages(doc["selected_pdf_pages"])

        # pass 1, baca halaman dan deteksi bab, halaman tanpa header ikut bab terdekat
        raw = {}
        chapter_of = {}
        for p in pages:
            lines = [l.strip() for l in reader.pages[p - 1].extract_text().splitlines()]
            raw[p] = lines
            ch = detect_chapter([l for l in lines if l])
            if ch:
                chapter_of[p] = ch
        last = None
        for p in pages:
            last = chapter_of.get(p, last)
            chapter_of[p] = last
        nxt = None
        for p in reversed(pages):
            nxt = chapter_of[p] or nxt
            chapter_of[p] = chapter_of[p] or nxt

        prev_chunk = None
        order = 0
        for p in pages:
            page_uri = KGR[f"{doc_id}_p{p}"]
            s.add((page_uri, RDF.type, KGMM.Page))
            s.add((page_uri, KGMM.pageNumber, Literal(p, datatype=XSD.positiveInteger)))
            s.add((page_uri, KGMM.pageOf, doc_uri))
            s.add((doc_uri, KGMM.contains, page_uri))
            stats["page"] += 1

            container = doc_uri
            if chapter_of[p]:
                num, title = chapter_of[p]
                container = KGR[f"{doc_id}_ch{num}"]
                s.add((container, RDF.type, KGMM.Chapter))
                s.add((container, KGMM.sectionNumber, Literal(num)))
                s.add((container, KGMM.title, Literal(title)))
                s.add((doc_uri, KGMM.contains, container))

            lines = [l for l in raw[p] if l]

            # tabel bernomor di halaman ini
            skip = set()
            for a in tables_by_page.get((doc_id, p), []):
                span, rows = table_region(lines, a["number"])
                tbl = KGR[a["asset_id"]]
                t.add((tbl, RDF.type, KGMM.Table))
                t.add((tbl, KGMM.onPage, page_uri))
                t.add((tbl, KGMM.assetNumber, Literal(a["number"])))
                t.add((tbl, KGMM.isNumbered, Literal(True)))
                t.add((tbl, KGMM.caption, Literal(fix_spacing(a["title_first_line"]))))
                t.add((tbl, KGMM.extractedBy, KGMM.TextParser))
                t.add((container, KGMM.contains, tbl))
                stats["table"] += 1
                if span:
                    skip.update(range(span[0], span[1]))
                if len(rows) < 2 or a["asset_id"] in DOT_TABLES:
                    # tabel berisi titik warna, teksnya tidak terbaca parser
                    t.add((tbl, KGMM.confidence, Literal(0.2, datatype=XSD.decimal)))
                    t.add((tbl, RDFS.comment, Literal("Isi sel berupa simbol atau warna, perlu diisi manual atau lewat VLM.", lang="id")))
                    if len(rows) < 2:
                        continue
                else:
                    t.add((tbl, KGMM.confidence, Literal(0.6, datatype=XSD.decimal)))
                t.add((tbl, KGMM.textContent, Literal(fix_spacing(" | ".join(rows)))))
                for i, row in enumerate(rows):
                    row_uri = KGR[f"{a['asset_id']}_R{i}"]
                    t.add((row_uri, RDF.type, KGMM.TableRow))
                    t.add((tbl, KGMM.hasRow, row_uri))
                    t.add((row_uri, KGMM.readingOrder, Literal(i, datatype=XSD.nonNegativeInteger)))
                    t.add((row_uri, KGMM.textContent, Literal(fix_spacing(row))))
                    stats["row"] += 1

            # narasi, buang header, caption, notes, label sumbu
            prose = []
            for i, line in enumerate(lines):
                if i in skip or NOISE.match(line) or CAPTION.match(line) or FIG_META.match(line):
                    continue
                if any(pat.match(line) for pat in CHAPTER_PATTERNS):
                    continue
                if is_prose(line):
                    prose.append(line)
            text = fix_spacing(" ".join(prose))
            if not text:
                continue

            for k, chunk in enumerate(split_chunks(text), 1):
                cid = f"{doc_id}_p{p}_T{k}"
                c = KGR[cid]
                t.add((c, RDF.type, KGMM.TextChunk))
                t.add((c, KGMM.onPage, page_uri))
                t.add((c, KGMM.readingOrder, Literal(order, datatype=XSD.nonNegativeInteger)))
                t.add((c, KGMM.textContent, Literal(chunk)))
                t.add((c, KGMM.extractedBy, KGMM.TextParser))
                t.add((container, KGMM.contains, c))
                if prev_chunk is not None:
                    t.add((prev_chunk, KGMM.nextChunk, c))
                prev_chunk = c
                order += 1
                stats["chunk"] += 1

                seen = set()
                for kind, a, b in REF.findall(chunk):
                    number = f"{a}.{b}"
                    target_id = f"{doc_id}_{kind.upper()}_{number}"
                    if target_id in seen:
                        continue
                    seen.add(target_id)
                    if target_id in asset_ids:
                        target = KGR[target_id]
                        prop = KGMM.refersToFigure if kind == "Figure" else KGMM.refersToTable
                        t.add((c, prop, target))
                        t.add((c, KGMM.explains, target))
                        link = KGR[f"link_{cid}__{target_id}"]
                        t.add((link, RDF.type, KGMM.VisualTextualLink))
                        t.add((link, KGMM.linkSource, c))
                        t.add((link, KGMM.linkTarget, target))
                        t.add((link, KGMM.linkMethod, KGMM.ExplicitReference))
                        t.add((link, KGMM.confidence, Literal(1.0, datatype=XSD.decimal)))
                        stats["link"] += 1
                    else:
                        t.add((c, KGMM.unresolvedReference, Literal(f"{kind} {number}")))
                        unresolved.append((cid, f"{kind} {number}"))

    out_dir.mkdir(parents=True, exist_ok=True)
    s.serialize(out_dir / "structure.ttl", format="turtle")
    t.serialize(out_dir / "text.ttl", format="turtle")

    print(f"halaman {stats['page']}, chunk {stats['chunk']}, tabel {stats['table']}, baris tabel {stats['row']}, link {stats['link']}")
    print(f"structure.ttl {len(s)} triple, text.ttl {len(t)} triple")
    print(f"rujukan tanpa target {len(unresolved)}")
    for cid, ref in unresolved:
        print(f"  {cid}: {ref}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", type=Path, default=ROOT / "corpus")
    ap.add_argument("--out", type=Path, default=ROOT / "data")
    args = ap.parse_args()
    main(args.corpus, args.out)
