"use client";

// visualisasi subgraf hasil retrieval, tata letak radial tanpa dependency tambahan
import type { GraphEdge, GraphNode } from "./types";
import styles from "./qa.module.css";

const RING: Record<string, number> = { "entity-seed": 0, entity: 1, page: 3 };
const COLOR: Record<string, string> = {
  "entity-seed": "#1f6feb",
  entity: "#6e9bf0",
  page: "#98a2b3",
  TextChunk: "#12b76a",
  TableRow: "#f79009",
  Table: "#f79009",
  Chart: "#9e77ed",
  Diagram: "#9e77ed",
  Image: "#9e77ed",
};
const W = 760;
const H = 520;

function ringOf(n: GraphNode): number {
  return RING[n.group] ?? 2;
}

export default function SubgraphView({ nodes, edges }: { nodes: GraphNode[]; edges: GraphEdge[] }) {
  if (!nodes.length) return <p className={styles.muted}>Subgraf kosong, tidak ada entitas yang terdeteksi.</p>;
  const rings: GraphNode[][] = [[], [], [], []];
  nodes.forEach((n) => rings[ringOf(n)].push(n));
  const radius = [rings[0].length > 1 ? 50 : 0, 140, 210, 250];
  const pos = new Map<string, { x: number; y: number }>();
  rings.forEach((ring, r) => {
    ring.forEach((n, i) => {
      const a = (2 * Math.PI * i) / Math.max(ring.length, 1) + r * 0.35;
      pos.set(n.id, { x: W / 2 - 40 + radius[r] * 1.15 * Math.cos(a), y: H / 2 + radius[r] * Math.sin(a) });
    });
  });
  return (
    <div className={styles.graphWrap}>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Subgraf knowledge graph untuk pertanyaan ini">
        {edges.map((e, i) => {
          const s = pos.get(e.source);
          const t = pos.get(e.target);
          if (!s || !t) return null;
          return (
            <g key={i}>
              <line x1={s.x} y1={s.y} x2={t.x} y2={t.y} stroke="#d0d5dd" strokeWidth={1} />
              {e.label !== "onPage" && e.label !== "mentions" && (
                <text x={(s.x + t.x) / 2} y={(s.y + t.y) / 2} className={styles.edgeLabel}>
                  {e.label}
                </text>
              )}
            </g>
          );
        })}
        {nodes.map((n) => {
          const p = pos.get(n.id)!;
          const seed = n.group === "entity-seed";
          return (
            <g key={n.id}>
              <title>{`${n.id} (${n.group})`}</title>
              <circle cx={p.x} cy={p.y} r={seed ? 10 : 6} fill={COLOR[n.group] ?? "#667085"} />
              <text x={p.x + 9} y={p.y + 4} className={seed ? styles.nodeSeed : styles.nodeLabel}>
                {n.label.length > 28 ? n.label.slice(0, 27) + "…" : n.label}
              </text>
            </g>
          );
        })}
      </svg>
      <div className={styles.legend}>
        <span><i style={{ background: COLOR["entity-seed"] }} /> entitas pertanyaan</span>
        <span><i style={{ background: COLOR.entity }} /> entitas terkait</span>
        <span><i style={{ background: COLOR.TextChunk }} /> teks</span>
        <span><i style={{ background: COLOR.Table }} /> tabel</span>
        <span><i style={{ background: COLOR.Chart }} /> grafik</span>
        <span><i style={{ background: COLOR.page }} /> halaman</span>
      </div>
    </div>
  );
}
