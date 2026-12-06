"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import styles from "./entity.module.css";

export default function EntityIndex() {
  const [id, setId] = useState("");
  const router = useRouter();
  return <section className={`card ${styles.page}`}><div className={styles.eyebrow}>KNOWLEDGE GRAPH</div>
    <h1>Entity View</h1><p>Lihat atribut, hubungan, serta bukti teks dan visual dari satu entitas.</p>
    <form className={styles.form} onSubmit={(event) => { event.preventDefault(); if (id.trim()) router.push(`/entity/${encodeURIComponent(id.trim())}`); }}>
      <label htmlFor="entity-id">ID entitas atau aset</label>
      <div><input id="entity-id" value={id} onChange={(e) => setId(e.target.value)} placeholder="China, ent:LFP, atau kgr:BSET2024_p27_T1" required /><button type="submit">Buka entitas</button></div>
    </form>
    <p>Contoh entitas seed: <Link href="/entity/China">China</Link> · <Link href="/entity/Indonesia">Indonesia</Link> · <Link href="/entity/LFP">LFP</Link></p>
    <p>Aset RDF yang sudah tersedia: <Link href="/entity/kgr%3ABSET2024_p27_T1">Teks BSET2024 halaman 27</Link></p>
  </section>;
}
