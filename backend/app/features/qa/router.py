# task 15 (retrieval subgraf graphrag) dan task 16 (chat qa ber-sitasi), pic abid
import time

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.core.responses import fail, ok

from . import extractive, llm
from .retrieval import evidence_card, get_index, retrieve

router = APIRouter(prefix="/api/qa", tags=["qa"])

MAX_QUESTION = 500

EXAMPLES = [
    {"cq": "CQ1", "question": "Elemen visual mana yang menggambarkan baterai LFP?"},
    {"cq": "CQ2", "question": "Seberapa besar kenaikan harga lithium 2021-2022 dan penurunannya setelah itu?"},
    {"cq": "CQ2", "question": "Di Table 2.1, siapa yang menargetkan 100% pada penjualan LDV tepat 2035?"},
    {"cq": "CQ3", "question": "Entitas apa yang muncul bersama CATL?"},
    {"cq": "CQ4", "question": "CATL berinvestasi di produsen kobalt mana, dan kebijakan apa di negara operasinya yang kemudian memengaruhi harga kobalt?"},
    {"cq": "CQ5", "question": "Mengapa harga lithium naik pada awal 2026, dan apa implikasinya bagi sodium-ion?"},
]


class Turn(BaseModel):
    role: str
    content: str


class QuestionIn(BaseModel):
    question: str
    history: list[Turn] = Field(default_factory=list)
    useLlm: bool = True


def _validate(body: QuestionIn):
    q = body.question.strip()
    if not q:
        return None, fail("pertanyaan tidak boleh kosong", 400)
    if len(q) > MAX_QUESTION:
        return None, fail(f"pertanyaan maksimal {MAX_QUESTION} karakter", 400)
    return q, None


def _last_user_question(history: list[Turn]) -> str:
    for turn in reversed(history):
        if turn.role == "user" and turn.content.strip():
            return turn.content.strip()
    return ""


def _retrieval_payload(r) -> dict:
    return {
        "entities": [
            {"id": l.id, "label": l.label, "type": l.type, "matched": l.matched, "method": l.method}
            for l in r.links
        ],
        "keywords": r.keywords,
        "citations": [evidence_card(n, ev) for n, ev in enumerate(r.evidence, start=1)],
        "subgraph": r.subgraph,
        "queries": r.queries,
    }


@router.get("/status")
def status():
    index = get_index()
    return ok({
        "llmEnabled": llm.enabled(),
        "model": llm.MODEL if llm.enabled() else None,
        "assets": len(index.assets),
        "entities": len(index.entities),
        "indexMs": index.load_ms,
    })


@router.get("/examples")
def examples():
    return ok(EXAMPLES)


@router.post("/retrieve")
def retrieve_only(body: QuestionIn):
    """subgraf dan paket bukti saja, tanpa llm, untuk debugging dan demo graphrag"""
    q, error = _validate(body)
    if error:
        return error
    t0 = time.perf_counter()
    r = retrieve(q, _last_user_question(body.history))
    data = _retrieval_payload(r)
    data["timing"] = {"retrievalMs": round((time.perf_counter() - t0) * 1000)}
    return ok(data)


@router.post("")
def ask(body: QuestionIn):
    q, error = _validate(body)
    if error:
        return error
    t0 = time.perf_counter()
    try:
        r = retrieve(q, _last_user_question(body.history))
    except Exception:  # triplestore mati atau data rusak
        return fail("knowledge graph tidak bisa diakses, coba muat ulang data", 503)
    t_retrieval = time.perf_counter() - t0

    mode, model, warning, usage = "extractive", None, None, {}
    segments: list[dict] = []
    if not r.evidence:
        segments = [{"text": "Tidak ada bukti di knowledge graph yang cocok dengan pertanyaan ini. "
                             "Coba sebut entitas seperti lithium, cobalt, CATL, atau LFP.", "citations": []}]
    elif body.useLlm and llm.enabled():
        try:
            result = llm.ask(q, r.evidence, [t.model_dump() for t in body.history])
            segments, mode, model, usage = result.segments, "llm", result.model, result.usage
        except llm.LlmUnavailable as exc:
            warning = f"{exc}; jawaban beralih ke mode tanpa LLM"
    elif body.useLlm:
        warning = "GEMINI_API_KEY belum diatur atau LLM dimatikan, jawaban memakai mode tanpa LLM"
    if not segments:
        segments = extractive.answer(q, r.evidence)

    data = _retrieval_payload(r)
    cited = {c["n"] for s in segments for c in s["citations"]}
    for card in data["citations"]:
        card["cited"] = card["n"] in cited
    data.update({
        "question": q,
        "mode": mode,
        "model": model,
        "warning": warning,
        "answer": {"text": "".join(s["text"] for s in segments), "segments": segments},
        "usage": usage,
        "timing": {
            "retrievalMs": round(t_retrieval * 1000),
            "totalMs": round((time.perf_counter() - t0) * 1000),
        },
    })
    return ok(data)
