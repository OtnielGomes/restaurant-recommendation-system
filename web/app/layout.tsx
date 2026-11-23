import type { Metadata } from "next";
import { Literata } from "next/font/google";

import "./globals.css";

const literata = Literata({ subsets: ["latin"], variable: "--font-literata" });

export const metadata: Metadata = {
  title: "Feed da sessão",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="pt-BR">
      <body className={`${literata.className} min-h-screen`}>{children}</body>
    </html>
  );
}
