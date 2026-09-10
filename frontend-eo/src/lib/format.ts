/** Formata uma data ISO como "27 ago" (dia + mês abreviado, em português) — usado nos metadados de cada card de artigo. */
export function formatShortDate(iso: string): string {
  return new Date(iso).toLocaleDateString("pt-BR", { day: "2-digit", month: "short" }).replace(".", "");
}

/**
 * Horários de partida SEMPRE no fuso de Brasília (America/Sao_Paulo),
 * independente de onde o visitante está — a fonte (SportMonks) devolve UTC
 * com "Z", então basta fixar `timeZone` na formatação.
 */
const TZ_BRASILIA = "America/Sao_Paulo";

export function formatDataBR(iso: string | null | undefined): string {
  if (!iso) return "";
  return new Date(iso).toLocaleDateString("pt-BR", { timeZone: TZ_BRASILIA, day: "2-digit", month: "2-digit" });
}

export function formatHoraBR(iso: string | null | undefined): string {
  if (!iso) return "";
  return new Date(iso).toLocaleTimeString("pt-BR", { timeZone: TZ_BRASILIA, hour: "2-digit", minute: "2-digit" });
}

export function formatDataHoraBR(iso: string | null | undefined): string {
  if (!iso) return "";
  return `${formatDataBR(iso)} ${formatHoraBR(iso)}`;
}

/** Data por extenso, usada na barra fina do topo do Header (ex.: "27 de agosto de 2026"). */
export function formatLongDate(date: Date): string {
  return date.toLocaleDateString("pt-BR", { day: "numeric", month: "long", year: "numeric" });
}

import type { ArticleCategory } from "@/types/article";

/** Categorias que ganham a URL "bonita" `football/{categoria-en}/{competição}/{n}` — as outras (Estatísticas/Odds) continuam só em `/artigo/{slug}`. */
const CATEGORIA_URL_EN: Partial<Record<ArticleCategory, string>> = { noticia: "news", analise: "analysis" };

interface ArticleUrlInput {
  slug: string;
  category: ArticleCategory;
  competition_slug?: string;
  sequence_number?: number | null;
}

/**
 * URL de detalhe de um artigo. Aceita um slug solto (fallback — usado onde
 * só se tem o slug à mão, ex.: busca, "salvos") ou o artigo completo, caso
 * em que Notícia/Análise ganham a URL hierárquica
 * `football/{news|analysis}/{competição}/{n}`; qualquer outro caso cai no
 * permalink por slug (`/artigo/{slug}`), que continua funcionando sempre.
 */
export function articleUrl(article: string | ArticleUrlInput): string {
  if (typeof article === "string") return `/artigo/${article}`;

  const categoriaEn = CATEGORIA_URL_EN[article.category];
  if (categoriaEn && article.competition_slug && article.sequence_number) {
    return `/football/${categoriaEn}/${article.competition_slug}/${article.sequence_number}`;
  }
  return `/artigo/${article.slug}`;
}

//: Faixa Unicode dos "diacritical marks" (acentos combinantes) que sobram
//: depois de `.normalize("NFD")` decompor, por ex., "é" em "e" + acento
//: separado — usa `\uXXXX` escapado (não o caractere literal) para o
//: código-fonte não depender de como editor/terminal/encoding manuseiam
//: acento cru.
const MARCAS_DIACRITICAS = /[̀-ͯ]/g;

/** Converte um título livre em slug de URL (minúsculas, sem acento, espaços/símbolos viram "-") — usado pelo formulário de artigo do painel administrativo para sugerir o slug a partir do título. */
export function slugify(texto: string): string {
  return texto
    .normalize("NFD")
    .replace(MARCAS_DIACRITICAS, "")
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
}
