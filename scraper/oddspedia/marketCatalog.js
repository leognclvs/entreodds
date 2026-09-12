// Mapeia nomes/rótulos como o Oddspedia devolve pro catálogo de mercados/seleções que já existe
// no EntreOdds (markets/market_selections) — evita criar "Resultado final" como mercado
// duplicado quando já existe "Match Winner", etc. Qualquer mercado/rótulo sem alias aqui não é
// erro: cria um mercado/seleção novo automaticamente (mesmo espírito self-heal já usado em todo
// o scraper) — o admin revisa/renomeia depois em /admin/mercados se quiser.
//
// Confirmado contra dado real (2. Projetos/oddspedia/scratch_offers.json e
// odds_movements_api.json) só pros mercados sem linha listados abaixo. Os de linha (Total de
// Gols/Cantos/Cartões) seguem o padrão já visto no catálogo atual do EntreOdds — um mercado só
// por tipo, com uma seleção "Over X.X"/"Under X.X" por linha (confirmado via /admin/mercados:
// "Total Gols"/"Total Cartões"/"Total Escanteios" já existem assim, não como um mercado por
// linha).
//
// Vários mercados vêm da Oddspedia em mais de um período (Fim do Jogo/1º Tempo/2º Tempo) — ver
// resolveMarketName abaixo pra como isso vira um mercado do catálogo por período em vez de
// colidir tudo no de jogo inteiro.

import { PERIOD_FULL_MATCH } from './client.js';

// oddspedia market name (sem linha) -> nome do nosso mercado
export const MARKET_NAME_ALIASES = {
  'resultado final': 'Match Winner',
  'ambas as equipes marcam': 'Ambos Marcam',
  'chance dupla': 'Dupla Chance',
  'empate sem aposta': 'Empate Anula Aposta',
};

// oddspedia market name (sem linha) -> { rótulo oddspedia (minúsculo) -> nosso rótulo }
export const SELECTION_LABEL_ALIASES = {
  'resultado final': { casa: 'Casa', x: 'Empate', fora: 'Fora' },
  'ambas as equipes marcam': { sim: 'Sim', 'não': 'Não', nao: 'Não' },
  'chance dupla': { '1x': 'Casa ou Empate', '12': 'Casa ou Fora', x2: 'Empate ou Fora' },
  'empate sem aposta': { casa: 'Casa', fora: 'Fora' },
};

// oddspedia market name (COM linha) -> nome do nosso mercado (um mercado só, várias linhas como
// seleções — ver comentário acima).
export const LINE_MARKET_NAME_ALIASES = {
  'total de gols': 'Total Gols',
  'total de cantos': 'Total Escanteios',
  'total de cartões': 'Total Cartões',
};

function normalize(text) {
  return String(text ?? '').trim().toLowerCase();
}

// `periodName` vem direto de offer.period_name (client.js#offerFromOdd), sem tabela de tradução
// própria — repassa o texto que a Oddspedia já manda ("1º Tempo"/"2º Tempo", eventual "Prorrogação"
// futura etc.) como sufixo do nome resolvido, então cobre qualquer período novo sem precisar de
// mudança de código aqui. Só o período "Fim do Jogo" fica sem sufixo — ele é o mercado "principal"
// de sempre, mantém o nome que já existia antes desta função saber sobre período.
export function resolveMarketName(oddspediaMarketName, line, periodName) {
  const key = normalize(oddspediaMarketName);
  const base = line != null
    ? (LINE_MARKET_NAME_ALIASES[key] ?? oddspediaMarketName)
    : (MARKET_NAME_ALIASES[key] ?? oddspediaMarketName);
  if (periodName && periodName !== PERIOD_FULL_MATCH) return `${base} — ${periodName}`;
  return base;
}

// `outcomeIndex` é a posição (1-based) da seleção dentro do offer (mesma ordem de "1"/"2"/"3" na
// resposta de getOddsMovements) — usado como fallback quando não há alias nem oddsnames
// confiável. `oddsnames` vem do próprio mercado (market.oddsnames na resposta de getMatchOdds).
export function resolveSelectionLabel(oddspediaMarketName, line, outcomeIndex, oddsnames) {
  if (line != null) {
    const key = normalize(oddspediaMarketName);
    if (LINE_MARKET_NAME_ALIASES[key]) {
      // Só os mercados que sabemos ser mesmo Over/Under de verdade (Total de Gols/Cantos/
      // Cartões — confirmado contra dado real) usam essa convenção. A primeira posição é
      // sempre "Over", a segunda "Under".
      return outcomeIndex === 1 ? `Over ${line}` : `Under ${line}`;
    }
    // Qualquer outro mercado com linha (Handicap, Resultado Correto, Intervalo/Fim do Jogo...)
    // NÃO é Over/Under — rotular assim ficaria sem sentido e, pior, colide entre seleções
    // diferentes da mesma linha quando há mais de 2 outcomes (ex.: Handicap Europeu tem
    // Casa/Empate/Fora — "Under {linha}" pra duas delas apagaria uma com os dados da outra).
    // Combina o rótulo real (oddsnames) com a linha, que é o que garante ficar único.
    const base = Array.isArray(oddsnames) && oddsnames[outcomeIndex - 1] ? String(oddsnames[outcomeIndex - 1]) : `Seleção ${outcomeIndex}`;
    return `${base} ${line}`;
  }
  const key = normalize(oddspediaMarketName);
  const alias = SELECTION_LABEL_ALIASES[key];
  if (alias) {
    const byOddsname = Array.isArray(oddsnames) ? normalize(oddsnames[outcomeIndex - 1]) : null;
    if (byOddsname && alias[byOddsname]) return alias[byOddsname];
  }
  if (Array.isArray(oddsnames) && oddsnames[outcomeIndex - 1]) {
    return String(oddsnames[outcomeIndex - 1]);
  }
  return `Seleção ${outcomeIndex}`;
}
