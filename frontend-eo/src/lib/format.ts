/** Formata uma data ISO como "27 ago" (dia + mês abreviado, em português) — usado nos metadados de cada card de artigo. */
export function formatShortDate(iso: string): string {
  return new Date(iso).toLocaleDateString("pt-BR", { day: "2-digit", month: "short" }).replace(".", "");
}

/** Data por extenso, usada na barra fina do topo do Header (ex.: "27 de agosto de 2026"). */
export function formatLongDate(date: Date): string {
  return date.toLocaleDateString("pt-BR", { day: "numeric", month: "long", year: "numeric" });
}

/** URL de detalhe de um artigo a partir do slug. */
export function articleUrl(slug: string): string {
  return `/artigo/${slug}`;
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
