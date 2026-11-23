import type { Metadata } from "next";
import { Literata } from "next/font/google";

import "./globals.css";
import { PAGE_DESCRIPTION, PAGE_TITLE, readSiteUrl } from "./site";

const literata = Literata({ subsets: ["latin"], variable: "--font-literata" });

export async function generateMetadata(): Promise<Metadata> {
  const site = await readSiteUrl();
  return {
    metadataBase: new URL(site),
    title: PAGE_TITLE,
    description: PAGE_DESCRIPTION,
    alternates: { canonical: "/" },
    openGraph: {
      title: PAGE_TITLE,
      description: PAGE_DESCRIPTION,
      url: "/",
    },
  };
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="pt-BR">
      <body className={`${literata.className} min-h-screen`}>{children}</body>
    </html>
  );
}
