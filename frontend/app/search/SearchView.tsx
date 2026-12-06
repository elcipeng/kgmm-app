"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import styles from "./search.module.css";

type EntityHit = {
  id: string;
  uri: string;
  label: string;
  type: string;
  altLabels: string[];
  description: string | null;
  wikidata: string | null;
  mentions: number;
  documents: string[];
  score: number;
};
type AssetHit = {
  id: string;
  kind: string;
  docId: string | null;
  page: number | null;
  snippet: string;
  hits: number;
  entities: { id: string; label: string }[];
};
type SearchData = {
  query: string;
  type: string | null;
  entities: EntityHit[];
  entityTotal: number;
  types: { type: string; count: number }[];
  assets: AssetHit[];
  assetTotal: number;
};

const TYPE_LABEL: Record<string, string> = {
  Company: "Perusahaan",
  Organization: "Organisasi",
  Country: "Negara",
  Region: "Kawasan",
  Mineral: "Mineral",
  BatteryChemistry: "Kimia baterai",
  BatteryTechnology: "Teknologi baterai",
  VehicleType: "Jenis kendaraan",
  Process: "Proses",
  Policy: "Kebijakan",
};
const KIND_LABEL: Record<string, string> = {
  TextChunk: "Teks",
  TableRow: "Baris tabel",
  Table: "Tabel",
  Chart: "Grafik",
  Diagram: "Diagram",
  Image: "Gambar",
};
const SUGGESTIONS = ["CATL", "cobalt", "LFP", "Indonesia", "export ban", "recycling"];

function Highlight({ text, q }: { text: string; q: string }) {
  if (q.length < 2) return <>{text}</>;
  const parts = text.split(new RegExp(`(${q.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")})`, "gi"));
  return (
    <>
      {parts.map((p, i) => (p.toLowerCase() === q.toLowerCase() ? <mark key={i}>{p}</mark> : <span key={i}>{p}</span>))}
    </>
  );
}

export default function SearchView({ initialQ, initialType }: { initialQ: string; initialType: string | null }) {
  const router = useRouter();
  const [q, setQ] = useState(initialQ);
  const [type, setType] = useState<string | null>(initialType);
  const [data, setData] = useState<SearchData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const seq = useRef(0);

  useEffect(() => {
    const id = ++seq.current;
    const t = setTimeout(async () => {
      setLoading(true);
      const params = new URLSearchParams();
      if (q.trim()) params.set("q", q.trim());
      if (type) params.set("type", type);
      router.replace(`/search${params.size ? `?${params}` : ""}`, { scroll: false });
      params.set("limit", "30");
      const r = await api<SearchData>(`/api/search?${params}`);
      if (id !== seq.current) return; // hasil request lama dibuang
      setLoading(false);
      if (r.ok) {
        setData(r.data);
        setError(null);
      } else {
        setError(r.error);
      }
    }, 250);
    return () => clearTimeout(t);
  }, [q, type, router]);

  const query = data?.query ?? "";

  return (
    <div>
      <div className={styles.header}>
        <h1>Search</h1>
        <p>Cari entitas domain (perusahaan, negara, mineral, kimia baterai, kebijakan) dan potongan sumber yang menyebutnya.</p>
      </div>

      <input
        className={styles.input}
        value={q}
        autoFocus
        placeholder="Misalnya CATL, cobalt, LFP, export ban"
        onChange={(e) => {
          setQ(e.target.value);
          setType(null);
        }}
        aria-label="Kata kunci pencarian"
      />

      <div className={styles.chips}>
        {!q.trim() &&
          SUGGESTIONS.map((s) => (
            <button key={s} className={styles.chip} onClick={() => setQ(s)}>
              {s}
            </button>
          ))}
        {q.trim() && data && data.types.length > 0 && (
          <>
            <button className={`${styles.chip} ${!type ? styles.chipActive : ""}`} onClick={() => setType(null)}>
              Semua
            </button>
            {data.types.map((t) => (
              <button
                key={t.type}
                className={`${styles.chip} ${type === t.type ? styles.chipActive : ""}`}
                onClick={() => setType(type === t.type ? null : t.type)}
              >
                {TYPE_LABEL[t.type] ?? t.type} <span>{t.count}</span>
              </button>
            ))}
          </>
        )}
      </div>

      {error && <div className={styles.error}>{error}</div>}

      {data && (
        <div className={styles.results}>
          <section>
            <h2>
              Entitas <span>{data.entityTotal}</span>
              {loading && <em> memuat...</em>}
            </h2>
            {data.entities.length === 0 && <p className={styles.empty}>Tidak ada entitas yang cocok.</p>}
            <ul className={styles.entityList}>
              {data.entities.map((e) => (
                <li key={e.id}>
                  <Link href={`/entity/${encodeURIComponent(e.id)}`} className={`card ${styles.entity}`}>
                    <div className={styles.entityTop}>
                      <strong>
                        <Highlight text={e.label} q={query} />
                      </strong>
                      <span className={styles.badge}>{TYPE_LABEL[e.type] ?? e.type}</span>
                    </div>
                    {e.description && <p className={styles.desc}>{e.description}</p>}
                    {e.altLabels.length > 0 && <p className={styles.alt}>juga: {e.altLabels.join(", ")}</p>}
                    <div className={styles.stats}>
                      <span>{e.mentions} aset</span>
                      {e.documents.length > 0 && <span>{e.documents.join(", ")}</span>}
                      <span className={styles.mono}>ent:{e.id}</span>
                    </div>
                  </Link>
                </li>
              ))}
            </ul>
            {data.entityTotal > data.entities.length && (
              <p className={styles.more}>
                Menampilkan {data.entities.length} dari {data.entityTotal}. Persempit kata kunci atau pilih tipe.
              </p>
            )}
          </section>

          {query.length >= 2 && !data.type && (
            <section>
              <h2>
                Potongan sumber <span>{data.assetTotal}</span>
              </h2>
              {data.assets.length === 0 && <p className={styles.empty}>Tidak ada teks, tabel, atau caption yang memuat kata ini.</p>}
              <ul className={styles.assetList}>
                {data.assets.map((a) => (
                  <li key={a.id} className={`card ${styles.asset}`}>
                    <div className={styles.assetTop}>
                      <span className={styles.badge}>{KIND_LABEL[a.kind] ?? a.kind}</span>
                      <span>
                        {a.docId ?? "?"}
                        {a.page !== null && `, hlm. ${a.page}`}
                      </span>
                      <span className={styles.mono}>kgr:{a.id}</span>
                    </div>
                    <p className={styles.snippet}>
                      <Highlight text={a.snippet} q={query} />
                    </p>
                    {a.entities.length > 0 && (
                      <div className={styles.mentions}>
                        {a.entities.map((e) => (
                          <Link key={e.id} href={`/entity/${encodeURIComponent(e.id)}`}>
                            {e.label}
                          </Link>
                        ))}
                      </div>
                    )}
                  </li>
                ))}
              </ul>
              {data.assetTotal > data.assets.length && (
                <p className={styles.more}>
                  Menampilkan {data.assets.length} dari {data.assetTotal} potongan dengan kemunculan terbanyak.
                </p>
              )}
            </section>
          )}
        </div>
      )}
    </div>
  );
}
