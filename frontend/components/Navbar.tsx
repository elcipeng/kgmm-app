import Link from "next/link";

const links = [
  { href: "/", label: "Tanya" },
  { href: "/search", label: "Search" },
  { href: "/sparql", label: "SPARQL Console" },
];

export default function Navbar() {
  return (
    <header className="navbar">
      <Link href="/" className="brand">
        KGMM <span>EV Battery Knowledge Graph</span>
      </Link>
      <nav>
        {links.map((l) => (
          <Link key={l.href} href={l.href}>
            {l.label}
          </Link>
        ))}
      </nav>
    </header>
  );
}
