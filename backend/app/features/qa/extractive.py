# mode cadangan tanpa llm (task 16), pic abid
# jawaban disusun dari kalimat bukti paling relevan, setiap kalimat tetap disitasi
# dipakai saat api key gemini belum ada atau api gagal, agar demo tetap jalan
from .linking import tokens
from .retrieval import Evidence, search_tokens

MAX_POINTS = 5


def _best_block(ev: Evidence, query: set[str]) -> tuple[int, float]:
    best, best_score = 0, -1.0
    for i, block in enumerate(ev.blocks):
        if block.startswith(("Deskripsi buatan AI", "Kolom tabel", "Label legenda")):
            continue
        toks = set(tokens(block))
        s = len(toks & query) + (0.2 if any(ch.isdigit() for ch in block) else 0)
        if s > best_score:
            best, best_score = i, s
    return best, best_score


def answer(question: str, evidence: list[Evidence]) -> list[dict]:
    query = set(search_tokens(question))
    segments = [{"text": "Mode tanpa LLM: berikut kutipan bukti paling relevan dari knowledge graph.\n", "citations": []}]
    used = 0
    seen: set[str] = set()
    for n, ev in enumerate(evidence, start=1):
        if used >= MAX_POINTS:
            break
        i, s = _best_block(ev, query)
        if s <= 0 and used >= 2:
            continue
        block = ev.blocks[i]
        if block in seen:
            continue
        seen.add(block)
        where = ev.title
        segments.append({"text": f"- {block} ({where})", "citations": [
            {"n": n, "citedText": block, "startBlock": i, "endBlock": i + 1},
        ]})
        segments.append({"text": "\n", "citations": []})
        used += 1
    if used == 0:
        segments.append({"text": "Tidak ada bukti yang cocok dengan pertanyaan ini di knowledge graph.", "citations": []})
    return segments
