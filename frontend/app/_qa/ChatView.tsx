"use client";

// halaman tanya jawab multimodal ber-sitasi (task 16, pic abid)
import Link from "next/link";
import { FormEvent, KeyboardEvent, useEffect, useRef, useState } from "react";
import { API_URL, api } from "@/lib/api";
import SubgraphView from "./SubgraphView";
import type { EvidenceCard, Example, QaData, QaStatus } from "./types";
import styles from "./qa.module.css";

type Turn = { id: number; question: string; data?: QaData; error?: string };
type Tab = "sources" | "graph" | "sparql";

const FALLBACK_EXAMPLES: Example[] = [
  { cq: "CQ1", question: "Elemen visual mana yang menggambarkan baterai LFP?" },
  { cq: "CQ4", question: "CATL berinvestasi di produsen kobalt mana, dan kebijakan apa yang memengaruhi harga kobalt?" },
];

function entityHref(source: string): string {
  return `/entity/${encodeURIComponent(source)}`;
}

function Answer({ data, active, onCite }: { data: QaData; active: number | null; onCite: (n: number) => void }) {
  return (
    <div className={styles.answer}>
      {data.answer.segments.map((s, i) => (
        <span key={i}>
          {s.text}
          {[...new Set(s.citations.map((c) => c.n))].map((n) => {
            const quote = s.citations.find((c) => c.n === n)?.citedText ?? "";
            return (
              <button
                key={n}
                type="button"
                className={`${styles.cite} ${active === n ? styles.citeActive : ""}`}
                title={quote.slice(0, 240)}
                onClick={() => onCite(n)}
              >
                {n}
              </button>
            );
          })}
        </span>
      ))}
    </div>
  );
}

function SourceCard({ card, quotes, active }: { card: EvidenceCard; quotes: Set<string>; active: boolean }) {
  return (
    <li id={`src-${card.n}`} className={`card ${styles.source} ${active ? styles.sourceActive : ""}`}>
      <div className={styles.sourceTop}>
        <span className={styles.num}>{card.n}</span>
        <span className={styles.badge}>{card.kindLabel}</span>
        {card.cited && <span className={styles.badgeCited}>dikutip</span>}
        <strong className={styles.sourceTitle}>{card.title}</strong>
      </div>
      <div className={styles.sourceBody}>
        {card.imageUrl && (
          <a href={`${API_URL}${card.imageUrl}`} target="_blank" rel="noreferrer" className={styles.thumb}>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={`${API_URL}${card.imageUrl}`} alt={card.caption ?? card.title} loading="lazy" />
          </a>
        )}
        <ul className={styles.blocks}>
          {card.blocks.map((b, i) => (
            <li key={i} className={quotes.has(b) ? styles.quoted : b.startsWith("Deskripsi buatan AI") ? styles.ai : ""}>
              {b}
            </li>
          ))}
        </ul>
      </div>
      <div className={styles.sourceLinks}>
        {card.sourceUrl && (
          <a href={`${API_URL}${card.sourceUrl}`} target="_blank" rel="noreferrer">
            Buka PDF hlm. {card.page}
          </a>
        )}
        <Link href={entityHref(card.entityLink)}>Entity View</Link>
        {card.entities.slice(0, 4).map((e) => (
          <Link key={e} href={entityHref(`ent:${e}`)} className={styles.entityLink}>
            {e}
          </Link>
        ))}
        {card.via.length > 0 && <span className={styles.via}>jalur: {card.via.slice(0, 3).join("; ")}</span>}
      </div>
    </li>
  );
}

function Result({ data }: { data: QaData }) {
  const [tab, setTab] = useState<Tab>("sources");
  const [active, setActive] = useState<number | null>(null);
  const quotes = new Map<number, Set<string>>();
  data.answer.segments.forEach((s) =>
    s.citations.forEach((c) => {
      const card = data.citations[c.n - 1];
      if (!card) return;
      const set = quotes.get(c.n) ?? new Set<string>();
      card.blocks.slice(c.startBlock, c.endBlock).forEach((b) => set.add(b));
      quotes.set(c.n, set);
    }),
  );
  const sorted = [...data.citations].sort((a, b) => Number(b.cited ?? false) - Number(a.cited ?? false) || a.n - b.n);

  function onCite(n: number) {
    setActive(n);
    setTab("sources");
    requestAnimationFrame(() => document.getElementById(`src-${n}`)?.scrollIntoView({ behavior: "smooth", block: "center" }));
  }

  return (
    <div className={`card ${styles.result}`}>
      <div className={styles.meta}>
        <span className={data.mode === "llm" ? styles.modeLlm : styles.modeExt}>
          {data.mode === "llm" ? `LLM · ${data.model}` : "Tanpa LLM (kutipan bukti)"}
        </span>
        {data.entities.map((e) => (
          <Link key={e.id} href={entityHref(`ent:${e.id}`)} className={styles.entityChip} title={`cocok: "${e.matched}" (${e.method})`}>
            {e.label}
          </Link>
        ))}
        <span className={styles.timing}>{(data.timing.totalMs / 1000).toFixed(1)} dtk</span>
      </div>
      {data.warning && <p className={styles.warning}>{data.warning}</p>}
      <Answer data={data} active={active} onCite={onCite} />
      <div className={styles.tabs} role="tablist">
        {(
          [
            ["sources", `Sumber (${data.citations.length})`],
            ["graph", `Subgraf (${data.subgraph.nodes.length} node)`],
            ["sparql", `SPARQL (${data.queries.length})`],
          ] as [Tab, string][]
        ).map(([t, label]) => (
          <button key={t} type="button" role="tab" aria-selected={tab === t} className={tab === t ? styles.tabActive : styles.tab} onClick={() => setTab(t)}>
            {label}
          </button>
        ))}
      </div>
      {tab === "sources" && (
        <ul className={styles.sources}>
          {sorted.map((c) => (
            <SourceCard key={c.n} card={c} quotes={quotes.get(c.n) ?? new Set()} active={active === c.n} />
          ))}
        </ul>
      )}
      {tab === "graph" && <SubgraphView nodes={data.subgraph.nodes} edges={data.subgraph.edges} />}
      {tab === "sparql" && (
        <div className={styles.queries}>
          <p className={styles.muted}>
            Query yang dijalankan untuk mengambil subgraf. Salin ke <Link href="/sparql">SPARQL Console</Link> untuk mencoba sendiri
            (tambahkan prefix kgmm, kgr, dan ent).
          </p>
          {data.queries.map((q) => (
            <details key={q.name}>
              <summary>{q.name}</summary>
              <pre>{q.query}</pre>
            </details>
          ))}
        </div>
      )}
    </div>
  );
}

export default function ChatView() {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [status, setStatus] = useState<QaStatus | null>(null);
  const [examples, setExamples] = useState<Example[]>(FALLBACK_EXAMPLES);
  const [useLlm, setUseLlm] = useState(true);
  const bottom = useRef<HTMLDivElement>(null);
  const nextId = useRef(1);

  useEffect(() => {
    api<QaStatus>("/api/qa/status").then((r) => r.ok && setStatus(r.data));
    api<Example[]>("/api/qa/examples").then((r) => r.ok && setExamples(r.data));
  }, []);

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [turns]);

  async function ask(question: string) {
    const q = question.trim();
    if (!q || loading) return;
    const id = nextId.current++;
    const history = turns
      .filter((t) => t.data)
      .slice(-3)
      .flatMap((t) => [
        { role: "user", content: t.question },
        { role: "assistant", content: t.data!.answer.text },
      ]);
    setTurns((ts) => [...ts, { id, question: q }]);
    setInput("");
    setLoading(true);
    const r = await api<QaData>("/api/qa", { method: "POST", body: JSON.stringify({ question: q, history, useLlm }) });
    setTurns((ts) => ts.map((t) => (t.id === id ? (r.ok ? { ...t, data: r.data } : { ...t, error: r.error }) : t)));
    setLoading(false);
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    ask(input);
  }

  function onKey(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      ask(input);
    }
  }

  return (
    <div className={styles.page}>
      <div className={styles.header}>
        <div>
          <h1>Tanya Jawab Multimodal</h1>
          <p>
            Jawaban dari teks, tabel, dan grafik tiga laporan IEA lewat GraphRAG, lengkap dengan sitasi ke halaman dan elemen sumber.
          </p>
        </div>
        {status && (
          <div className={styles.status}>
            <span className={status.llmEnabled ? styles.dotOn : styles.dotOff} />
            {status.llmEnabled ? `LLM aktif (${status.model})` : "LLM belum dikonfigurasi, mode kutipan bukti"}
            <span className={styles.muted}>
              {status.assets} aset · {status.entities} entitas
            </span>
          </div>
        )}
      </div>

      {turns.length === 0 && (
        <div className={styles.examples}>
          {examples.map((ex) => (
            <button key={ex.question} type="button" className={styles.example} onClick={() => ask(ex.question)}>
              <span>{ex.cq}</span>
              {ex.question}
            </button>
          ))}
        </div>
      )}

      <div className={styles.thread}>
        {turns.map((t) => (
          <div key={t.id} className={styles.turn}>
            <p className={styles.question}>{t.question}</p>
            {t.data && <Result data={t.data} />}
            {t.error && <p className={styles.error}>{t.error}</p>}
            {!t.data && !t.error && <p className={styles.loading}>Mengambil subgraf dan menyusun jawaban…</p>}
          </div>
        ))}
        <div ref={bottom} />
      </div>

      <form className={styles.composer} onSubmit={onSubmit}>
        <textarea
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={onKey}
          placeholder="Tanya tentang baterai EV, mineral kritis, perusahaan, atau kebijakan… (Enter untuk kirim)"
          rows={2}
          maxLength={500}
          aria-label="Pertanyaan"
        />
        <div className={styles.composerBar}>
          <label className={styles.toggle}>
            <input type="checkbox" checked={useLlm} onChange={(e) => setUseLlm(e.target.checked)} /> Pakai LLM
          </label>
          {turns.length > 0 && (
            <button type="button" className={styles.clear} onClick={() => setTurns([])} disabled={loading}>
              Percakapan baru
            </button>
          )}
          <button type="submit" className={styles.send} disabled={loading || !input.trim()}>
            {loading ? "Memproses…" : "Tanya"}
          </button>
        </div>
      </form>
    </div>
  );
}
