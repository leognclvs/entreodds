const NOMES_PT: Record<string, string> = {
  Brazil: "Brasil",
  England: "Inglaterra",
  Spain: "Espanha",
  Germany: "Alemanha",
  France: "França",
  Italy: "Itália",
  Portugal: "Portugal",
  Netherlands: "Holanda",
  Europe: "Europa",
  "South America": "América do Sul",
  World: "Internacional",
};

export function nomePais(pais: string): string {
  return NOMES_PT[pais] || pais.trim() || "Outros";
}
