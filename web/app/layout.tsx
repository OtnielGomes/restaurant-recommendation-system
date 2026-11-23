import type { Metadata } from "next";
import { Literata, Source_Sans_3 } from "next/font/google";

import "./globals.css";
import { PAGE_DESCRIPTION, PAGE_TITLE, readSiteUrl } from "./site";

const literata = Literata({ subsets: ["latin"], variable: "--font-literata" });
const sourceSans = Source_Sans_3({ subsets: ["latin"], variable: "--font-sans" });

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

export const viewport = {
  themeColor: "#fff7f4",
  colorScheme: "light" as const,
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="pt-BR">
      <body className={`${literata.variable} ${sourceSans.variable} ${sourceSans.className} min-h-screen`}>{children}</body>
    </html>
  );
}
