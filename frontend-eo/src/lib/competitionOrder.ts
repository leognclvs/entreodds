/** Ids do Sofascore em ordem de importância dentro de cada país: divisões de cima para baixo, depois as copas. */
export const ORDEM_IMPORTANCIA = [
  17, 18, 24, 25, 19, 21, // Inglaterra: Premier League, Championship, League One, League Two, FA Cup, EFL Cup
  35, 44, 491, 217, // Alemanha: Bundesliga, 2. Bundesliga, 3. Liga, DFB Pokal
  325, 390, 1281, 10326, 373, // Brasil: Séries A, B, C, D e Copa do Brasil
  238, 239, 336, // Portugal: Primeira Liga, Segunda Liga, Taça de Portugal
  7, 679, 17015, // Europa: Champions League, Europa League, Conference League
  384, 480, // América do Sul: Libertadores, Sudamericana
  8, 54, 329, // Espanha: LaLiga, LaLiga 2, Copa del Rey
  34, 182, 335, // França: Ligue 1, Ligue 2, Coupe de France
  23, 53, 328, // Itália: Serie A, Serie B, Coppa Italia
  372, 1234, 382, 20096, // Estaduais: Paulistão A1/A2, Paranaense e 2ª divisão
];

export function importancia(tournamentId: number) {
  const posicao = ORDEM_IMPORTANCIA.indexOf(tournamentId);
  return posicao === -1 ? ORDEM_IMPORTANCIA.length : posicao;
}
