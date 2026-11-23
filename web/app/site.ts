import { connection } from "next/server";

export const PAGE_TITLE = "Feed de um consumidor";

export const PAGE_DESCRIPTION =
  "O visitante escolhe o consumidor e o distrito. A página mostra o feed da sessão, com destaque, restaurantes, pratos e cozinhas.";

export async function readSiteUrl(): Promise<string> {
  await connection();
  const raw = process.env.SITE_URL ?? "http://localhost:3000";
  return raw.replace(/\/$/, "");
}
