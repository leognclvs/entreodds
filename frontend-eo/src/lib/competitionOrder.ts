/** Ids do Sofascore em ordem de importância dentro de cada país: divisões de cima para baixo, depois as copas. Os blocos estão na ordem em que os países aparecem nos menus. */
export const ORDEM_IMPORTANCIA = [
  17, 18, 24, 25, 173, 176, 174, 19, 21, 334, 628, 346, // Inglaterra: Premier League, EFL (3 divisões), National League (3), FA Cup, EFL Cup, EFL Trophy, FA Trophy, Community Shield
  35, 44, 491, 42, 1083, 493, 1079, 1085, 217, 799, // Alemanha: Bundesliga, 2. Bundesliga, 3. Liga, 5 Regionalligas, DFB Pokal, Supercup
  325, 390, 1281, 10326, 373, 14602, 33495, // Brasil nacional: Séries A, B, C, D, Copa do Brasil, Supercopa, Copa Sul-Sudeste
  372, 1234, 1614, 382, 20096, 28750, // Estaduais SP e PR: Paulistão A1/A2/A3, Paranaense 1ª/2ª/3ª
  92, 18644, 377, 18643, 21133, 379, 20069, 376, 20070, 21065, // Estaduais RJ, RS, MG e SC
  238, 239, 17101, 10093, 336, 327, 345, // Portugal: Primeira Liga, Segunda Liga, Liga 3, Campeonato de Portugal, Taça, Taça da Liga, Supertaça
  7, 679, 17015, 465, // Europa: Champions League, Europa League, Conference League, Supercopa
  384, 480, 490, // América do Sul: Libertadores, Sudamericana, Recopa
  8, 54, 17073, 544, 329, 213, // Espanha: LaLiga, LaLiga 2, Primera e Segunda Federación, Copa del Rey, Supercopa
  34, 182, 183, 28153, 335, 339, // França: Ligue 1, Ligue 2, National, National 2, Coupe de France, Trophée des Champions
  23, 53, 11445, 11447, 11446, 11452, 1374, 1376, 1378, 1380, 1382, 1384, 1386, 1388, 1390, 1710, 328, 824, 341, // Itália: Serie A, B, C (gironi e playoffs), D (gironi e poule), Coppa Italia, Coppa Serie C, Supercoppa
  16, 357, 23674, // Mundial: Copa do Mundo, Mundial de Clubes, Copa Intercontinental
];

/** Campeonatos que o Sofascore divide em um torneio por girone: o menu mostra um item só ("Serie D") e a tela troca de girone por abas. */
export const FAMILIAS: Record<number, { nome: string; rotulo: string }> = {
  11445: { nome: "Serie C", rotulo: "Girone A" },
  11447: { nome: "Serie C", rotulo: "Girone B" },
  11446: { nome: "Serie C", rotulo: "Girone C" },
  11452: { nome: "Serie C", rotulo: "Playoffs" },
  1374: { nome: "Serie D", rotulo: "Girone A" },
  1376: { nome: "Serie D", rotulo: "Girone B" },
  1378: { nome: "Serie D", rotulo: "Girone C" },
  1380: { nome: "Serie D", rotulo: "Girone D" },
  1382: { nome: "Serie D", rotulo: "Girone E" },
  1384: { nome: "Serie D", rotulo: "Girone F" },
  1386: { nome: "Serie D", rotulo: "Girone G" },
  1388: { nome: "Serie D", rotulo: "Girone H" },
  1390: { nome: "Serie D", rotulo: "Girone I" },
  1710: { nome: "Serie D", rotulo: "Poule Scudetto" },
};

export function importancia(tournamentId: number) {
  const posicao = ORDEM_IMPORTANCIA.indexOf(tournamentId);
  return posicao === -1 ? ORDEM_IMPORTANCIA.length : posicao;
}
