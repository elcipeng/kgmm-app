# task 10, pic justin
import re
from fastapi import APIRouter
from pydantic import BaseModel
from app.core import store
from app.core.responses import ok, fail

router = APIRouter(prefix="/api/sparql", tags=["sparql"])

BLOCKED = re.compile(r"\b(INSERT|DELETE|LOAD|CLEAR|DROP|CREATE|ADD|MOVE|COPY)\b", re.I)


class QueryIn(BaseModel):
    query: str


@router.post("")
def run_query(body: QueryIn):
    if BLOCKED.search(body.query):
        return fail("console hanya untuk query baca (SELECT/ASK)")
    try:
        return ok(store.select(body.query, with_prefixes="PREFIX" not in body.query.upper()))
    except Exception as e:
        return fail(f"query error: {e}")
