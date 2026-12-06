"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api, API_URL } from "@/lib/api";
import styles from "./entity.module.css";
import { entityApiPath } from "./entity-id";

type Term = { type: string; value: string; datatype?: string; "xml:lang"?: string };
type Evidence = { asset: string; type: string; caption?: string; text?: string; description?: string;
  imageUrl?: string; sourceUrl?: string; bbox?: string; confidence?: string; docId?: string; page?: string; method?: string };
type Entity = { id: string; uri: string; label: string; types: string[]; inGraph: boolean;
  seed: { label: string; type: string; source: string } | null;
  attributes: { predicate: Term; value: Term }[];
  connections: { subject: Term; predicate: Term; label?: Term }[];
  evidence: Evidence[]; truncated: Record<string, boolean> };

function short(uri: string) {
  for (const [namespace, prefix] of [["http://example.org/kgmm/entity/", "ent:"],
    ["http://example.org/kgmm/resource/", "kgr:"], ["http://example.org/kgmm/ontology#", "kgmm:"],
    ["http://www.w3.org/1999/02/22-rdf-syntax-ns#", "rdf:"], ["http://www.w3.org/2000/01/rdf-schema#", "rdfs:"],
    ["http://www.w3.org/2004/02/skos/core#", "skos:"]]) {
    if (uri.startsWith(namespace)) return prefix + uri.slice(namespace.length);
  }
  return uri;
}

function Value({ term, label }: { term: Term; label?: string }) {
  const text = label ?? short(term.value);
  if (term.type === "uri") {
    if (/^http:\/\/example\.org\/kgmm\/(entity|resource)\//.test(term.value)) {
      return <Link href={`/entity/${encodeURIComponent(short(term.value))}`} title={term.value}>{text}</Link>;
    }
    if (/^https?:\/\//.test(term.value)) return <a href={term.value} target="_blank" rel="noreferrer">{text}</a>;
  }
  return <span>{text}{term["xml:lang"] && <small> @{term["xml:lang"]}</small>}</span>;
}

function Visual({ src, caption }: { src: string; caption: string }) {
  const [missing, setMissing] = useState(false);
  return missing ? <p className={styles.notice}>File gambar belum tersedia. Jalankan ekstraksi pada PDF sumber.</p>
    : <a href={API_URL + src} target="_blank" rel="noreferrer"><img src={API_URL + src} alt={caption} onError={() => setMissing(true)} className={styles.visual} /></a>;
}

export default function EntityView({ id }: { id: string }) {
  const [data, setData] = useState<Entity | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    let active = true;
    setData(null); setError(""); setLoading(true);
    api<Entity>(entityApiPath(id)).then((result) => {
      if (!active) return;
      if (result.ok) setData(result.data); else setError(result.error);
      setLoading(false);
    });
    return () => { active = false; };
  }, [id]);

  return <div className={styles.page}>
    <Link href="/entity" className={styles.back}>← Pilih entitas</Link>
    {loading && <p role="status">Memuat entitas dan bukti…</p>}
    {error && <section className="card" role="alert"><h1>Entitas tidak dapat ditampilkan</h1><p>{error}</p></section>}
    {data && <>
      <section className="card"><div className={styles.eyebrow}>ENTITY VIEW</div><h1>{data.label}</h1>
        <code className={styles.uri}>{data.uri}</code>
        <div className={styles.tags}>{data.types.map((t) => <span key={t}>{short(t)}</span>)}</div>
        {!data.inGraph && <p className={styles.notice}>Entitas ini baru terdaftar di CSV seed ({data.seed?.type}). Atribut RDF, koneksi, dan bukti akan muncul setelah data ekstraksi dimuat.</p>}
        {data.inGraph && !data.types.length && data.seed && <p className={styles.notice}>Entitas sudah terhubung dengan bukti. Label berasal dari CSV seed; atribut dan tipe RDF belum dimuat.</p>}
        <nav className={styles.tabs}><a href="#attributes">Atribut ({data.attributes.length})</a><a href="#connections">Koneksi ({data.connections.length})</a><a href="#evidence">Bukti ({data.evidence.length})</a></nav>
      </section>
      <section className="card" id="attributes"><h2>Atribut dan relasi keluar</h2>
        {data.attributes.length ? <div className={styles.scroll}><table><thead><tr><th>Properti</th><th>Nilai / tujuan</th></tr></thead><tbody>
          {data.attributes.map((a, i) => <tr key={i}><td title={a.predicate.value}>{short(a.predicate.value)}</td><td><Value term={a.value} /></td></tr>)}
        </tbody></table></div> : <p>Belum ada atribut RDF.</p>}
        {data.truncated.attributes && <p>Menampilkan 200 atribut pertama.</p>}
      </section>
      <section className="card" id="connections"><h2>Koneksi masuk</h2>
        {data.connections.length ? <div className={styles.scroll}><table><thead><tr><th>Sumber</th><th>Relasi ke entitas ini</th></tr></thead><tbody>
          {data.connections.map((c, i) => <tr key={i}><td><Value term={c.subject} label={c.label?.value} /></td><td>{short(c.predicate.value)}</td></tr>)}
        </tbody></table></div> : <p>Belum ada koneksi masuk.</p>}
        {data.truncated.connections && <p>Menampilkan 200 koneksi pertama.</p>}
      </section>
      <section id="evidence"><h2>Bukti teks dan visual</h2>
        {!data.evidence.length && <div className="card">Belum ada bukti yang ditautkan ke entitas ini.</div>}
        <div className={styles.evidence}>{data.evidence.map((e, i) => <article className="card" key={`${e.asset}-${i}`}>
          <div className={styles.eyebrow}>{short(e.type)}</div><h3>{e.caption || short(e.asset)}</h3>
          {e.imageUrl && <Visual src={e.imageUrl} caption={e.caption || short(e.asset)} />}
          {e.text && <blockquote>{e.text}</blockquote>}
          {e.description && <div className={styles.generated}><strong>Deskripsi hasil AI</strong><p>{e.description}</p></div>}
          <p>{e.docId ? `${e.docId} · halaman PDF ${e.page}` : "Lokasi sumber belum diisi"}</p>
          {e.method && <p className={styles.meta}>Metode: {short(e.method)}{e.confidence && ` · confidence ${e.confidence}`}</p>}
          {e.bbox && <p className={styles.meta}>Batas visual (poin PDF): {e.bbox}</p>}
          <div className={styles.actions}><Link href={`/entity/${encodeURIComponent(short(e.asset))}`}>Detail aset</Link>
            {e.sourceUrl && <a href={API_URL + e.sourceUrl} target="_blank" rel="noreferrer">Buka halaman sumber ↗</a>}</div>
        </article>)}</div>
        {data.truncated.evidence && <p>Menampilkan 100 bukti pertama.</p>}
      </section>
    </>}
  </div>;
}
