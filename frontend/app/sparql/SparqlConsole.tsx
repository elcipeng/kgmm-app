"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import styles from "./sparql.module.css";

type Term = { type: "uri" | "literal" | "typed-literal" | "bnode"; value: string; datatype?: string; "xml:lang"?: string };
type SparqlJson = { head: { vars?: string[] }; results?: { bindings: Record<string, Term>[] }; boolean?: boolean };
type RunResult = { result: SparqlJson; truncated: boolean; max_rows: number };
type Example = { id: string; title: string; query: string };

const PREFIXES: [string, string][] = [
  ["kgmm:", "http://example.org/kgmm/ontology#"],
  ["kgr:", "http://example.org/kgmm/resource/"],
  ["ent:", "http://example.org/kgmm/entity/"],
  ["corpus:", "http://example.org/kgmm/corpus/"],
  ["wd:", "http://www.wikidata.org/entity/"],
  ["xsd:", "http://www.w3.org/2001/XMLSchema#"],
  ["rdfs:", "http://www.w3.org/2000/01/rdf-schema#"],
  ["owl:", "http://www.w3.org/2002/07/owl#"],
];

function shorten(uri: string) {
  for (const [p, ns] of PREFIXES) if (uri.startsWith(ns)) return p + uri.slice(ns.length);
  return uri;
}

function Cell({ term }: { term?: Term }) {
  if (!term) return null;
  if (term.type !== "uri") return <span className={styles.literal}>{term.value}</span>;
  const short = shorten(term.value);
  if (short.startsWith("ent:")) {
    return <Link className={styles.uri} href={`/entity/${encodeURIComponent(short.slice(4))}`}>{short}</Link>;
  }
  if (short.startsWith("wd:")) {
    return <a className={styles.uri} href={term.value} target="_blank" rel="noreferrer">{short}</a>;
  }
  return <span className={styles.uri} title={term.value}>{short}</span>;
}

function toCsv(vars: string[], rows: Record<string, Term>[]) {
  const esc = (v: string) => `"${v.replace(/"/g, '""')}"`;
  return [vars.map(esc).join(","), ...rows.map((r) => vars.map((v) => esc(r[v]?.value ?? "")).join(","))].join("\n");
}

const DEFAULT_QUERY = `# tulis query SELECT atau ASK, prefix kgmm, kgr, ent, wd otomatis tersedia
SELECT ?kelas (COUNT(?s) AS ?jumlah) WHERE {
  ?s a ?kelas .
  FILTER(STRSTARTS(STR(?kelas), STR(kgmm:)))
}
GROUP BY ?kelas
ORDER BY DESC(?jumlah)`;

export default function SparqlConsole() {
  const [query, setQuery] = useState(DEFAULT_QUERY);
  const [examples, setExamples] = useState<Example[]>([]);
  const [active, setActive] = useState<string | null>(null);
  const [data, setData] = useState<RunResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [elapsed, setElapsed] = useState<number | null>(null);
  const editor = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    api<Example[]>("/api/sparql/examples").then((r) => r.ok && setExamples(r.data));
  }, []);

  async function run() {
    setLoading(true);
    setError(null);
    const t0 = performance.now();
    const r = await api<RunResult>("/api/sparql", { method: "POST", body: JSON.stringify({ query }) });
    setElapsed(Math.round(performance.now() - t0));
    setLoading(false);
    if (r.ok) setData(r.data);
    else {
      setData(null);
      setError(r.error);
    }
  }

  function pick(ex: Example) {
    setActive(ex.id);
    setQuery(ex.query);
    setData(null);
    setError(null);
    editor.current?.focus();
  }

  function download() {
    if (!data?.result.results) return;
    const vars = data.result.head.vars ?? [];
    const blob = new Blob([toCsv(vars, data.result.results.bindings)], { type: "text/csv" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `${active ?? "hasil"}.csv`;
    a.click();
    URL.revokeObjectURL(a.href);
  }

  const vars = data?.result.head.vars ?? [];
  const rows = data?.result.results?.bindings ?? [];
  const isAsk = typeof data?.result.boolean === "boolean";

  return (
    <div className={styles.layout}>
      <aside className={`card ${styles.sidebar}`}>
        <h2>Contoh query</h2>
        {examples.length === 0 && <p className={styles.empty}>Contoh belum termuat.</p>}
        {examples.map((ex) => (
          <button
            key={ex.id}
            className={`${styles.example} ${active === ex.id ? styles.exampleActive : ""}`}
            onClick={() => pick(ex)}
          >
            <span className={styles.exampleId}>{ex.id}</span>
            {ex.title}
          </button>
        ))}
      </aside>

      <section>
        <div className={styles.header}>
          <div>
            <h1>SPARQL Console</h1>
            <p>Jalankan query baca langsung ke knowledge graph. Hasil dibatasi {data?.max_rows ?? 1000} baris.</p>
          </div>
        </div>

        <textarea
          ref={editor}
          className={styles.editor}
          value={query}
          spellCheck={false}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => {
            if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
              e.preventDefault();
              run();
            }
          }}
        />

        <div className={styles.toolbar}>
          <button className={`${styles.button} ${styles.primary}`} onClick={run} disabled={loading || !query.trim()}>
            {loading ? "Menjalankan..." : "Jalankan"}
          </button>
          <button className={styles.button} onClick={download} disabled={!rows.length}>
            Unduh CSV
          </button>
          <span className={styles.hint}>Ctrl + Enter untuk menjalankan</span>
        </div>

        {error && <div className={styles.error}>{error}</div>}

        {data && (
          <>
            <div className={styles.meta}>
              {isAsk ? <span>ASK</span> : <span>{rows.length} baris</span>}
              {elapsed !== null && <span>{elapsed} ms</span>}
              {data.truncated && <span>dipotong ke {data.max_rows} baris pertama</span>}
            </div>
            {isAsk ? (
              <div className={`card ${styles.ask}`}>{data.result.boolean ? "true" : "false"}</div>
            ) : rows.length === 0 ? (
              <p className={styles.empty}>
                Query berhasil tetapi tidak ada hasil. Beberapa query CQ baru berisi setelah data gambar dan entitas masuk.
              </p>
            ) : (
              <div className={styles.tableWrap}>
                <table className={styles.table}>
                  <thead>
                    <tr>
                      {vars.map((v) => (
                        <th key={v}>{v}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((row, i) => (
                      <tr key={i}>
                        {vars.map((v) => (
                          <td key={v}>
                            <Cell term={row[v]} />
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </>
        )}
      </section>
    </div>
  );
}
