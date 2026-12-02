import type { Metadata } from "next";
import Navbar from "@/components/Navbar";
import "./globals.css";

export const metadata: Metadata = {
  title: "KGMM, EV Battery Knowledge Graph",
  description: "Tanya jawab multimodal berbasis knowledge graph",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="id">
      <body>
        <Navbar />
        <main>{children}</main>
        <footer className="footer">
          Sumber data IEA (2024, 2026), Licence CC BY 4.0. This is a work derived by AYDBELDAYTIN from IEA material and
          AYDBELDAYTIN is solely liable and responsible for this derived work. The derived work is not endorsed by the IEA
          or its Member countries in any manner.
        </footer>
      </body>
    </html>
  );
}
