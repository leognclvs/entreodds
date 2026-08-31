/**
 * Cliente HTTP para o servidor LOCAL do scraper (`scraper/server`, ver
 * `scraper/README.md`) — processo Node separado, sem relação com o backend
 * Django (`lib/api.ts`). Usado só pela tela Admin > Coleta > Coleta
 * Automática, para descobrir/coletar partidas.
 *
 * Autenticação própria e simples (chave compartilhada `SCRAPER_API_KEY`, ver
 * `scraper/server/auth.js`), bem diferente do JWT usado em `lib/api.ts`: o
 * scraper roda localmente, operado por um único admin — não há conceito de
 * "usuário logado" nele.
 */
import axios from "axios";

export const SCRAPER_URL = import.meta.env.VITE_SCRAPER_URL ?? "http://localhost:4310";

const apiKey = import.meta.env.VITE_SCRAPER_API_KEY;

export const scraperApi = axios.create({
  baseURL: `${SCRAPER_URL}/api`,
  headers: apiKey ? { Authorization: `Bearer ${apiKey}` } : undefined,
});
