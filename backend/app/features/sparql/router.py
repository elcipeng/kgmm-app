# task 10, pic justin
import re
from pathlib import Path

from fastapi import APIRouter
from pydantic import BaseModel

from app.core import config, store
from app.core.responses import ok, fail

router = APIRouter(prefix="/api/sparql", tags=["sparql"])

MAX_ROWS = 1000
EXAMPLE_DIRS = [Path(__file__).parent / "examples", config.ONTOLOGY_DIR / "queries"]
UPDATE_WORDS = re.compile(r"\b(INSERT|DELETE|LOAD|CLEAR|DROP|CREATE|ADD|MOVE|COPY|WITH)\b", re.I)
QUERY_FORM = re.compile(r"\b(SELECT|ASK|CONSTRUCT|DESCRIBE)\b", re.I)
PREFIX_DECL = re.compile(r"PREFIX\s+([\w-]*):", re.I)
DEFAULT_PREFIXES = {
    m.group(1): line for line in config.PREFIXES.strip().splitlines() if (m := PREFIX_DECL.match(line))
}


class QueryIn(BaseModel):
    query: str


def strip_literals(q: str) -> str:
    """buang iri, string, komentar, dan nama variabel supaya cek keyword tidak salah tangkap"""
    q = re.sub(r"<[^>\s]*>", "<>", q)
    q = re.sub(r'"""[\s\S]*?"""|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'', '""', q)
    q = re.sub(r"#[^\n]*", " ", q)
    return re.sub(r"[?$]\w+", "?v", q)


def with_missing_prefixes(q: str) -> str:
    declared = {m.lower() for m in PREFIX_DECL.findall(q)}
    missing = [line for name, line in DEFAULT_PREFIXES.items() if name.lower() not in declared]
    return "\n".join(missing) + "\n" + q if missing else q


@router.post("")
def run_query(body: QueryIn):
    q = body.query.strip()
    if not q:
        return fail("query kosong")
    bare = strip_literals(q)
    if UPDATE_WORDS.search(bare):
        return fail("console hanya untuk query baca, perintah ubah data tidak diizinkan")
    form = QUERY_FORM.search(bare)
    if not form or form.group(1).upper() not in ("SELECT", "ASK"):
        return fail("console hanya mendukung SELECT dan ASK")
    try:
        result = store.select(with_missing_prefixes(q), with_prefixes=False)
    except Exception as e:
        return fail(f"query error: {e}")

    bindings = result.get("results", {}).get("bindings")
    truncated = False
    if bindings is not None and len(bindings) > MAX_ROWS:
        result["results"]["bindings"] = bindings[:MAX_ROWS]
        truncated = True
    return ok({"result": result, "truncated": truncated, "max_rows": MAX_ROWS})


@router.get("/examples")
def examples():
    items = []
    for folder in EXAMPLE_DIRS:
        for f in sorted(folder.glob("*.rq")):
            text = f.read_text(encoding="utf-8")
            first = text.splitlines()[0] if text else ""
            title = first.lstrip("# ").strip() if first.startswith("#") else f.stem
            items.append({"id": f.stem, "title": title, "query": text})
    return ok(items)
