export default function Placeholder({ title, task, pic }: { title: string; task: string; pic: string }) {
  return (
    <section className="card placeholder">
      <h1>{title}</h1>
      <p>
        Halaman ini belum dibuat. {task}, PIC {pic}.
      </p>
    </section>
  );
}
