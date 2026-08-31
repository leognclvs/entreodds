// Parser puro do JSON copiado do DevTools ao inspecionar a resposta de
// GET /api/v1/getOddsMovements (Oddspedia) — colado manualmente pelo admin em MarketsTab.tsx,
// nunca buscado por automação (ver histórico: a rota é protegida por Cloudflare Managed
// Challenge para sessões automatizadas). Formato observado:
// {"generated_at":"...","data":{"1":{"moves":[{"t":"...","y":"2.25"},...],
//   "open":{"t":"...","y":"2.25"},"highest":{"t":"...","y":"2.4"},"lowest":{"t":"...","y":"2.25"}},
//   "2":{...},"3":{...}}}
// As chaves numéricas ("1","2","3"...) correspondem à ordem das seleções do mercado tal como
// exibidas no Oddspedia (ex.: Casa/Empate/Fora) — pareadas por posição com as seleções já
// cadastradas no mercado, mesmo princípio de pareamento por sort_order já usado em
// MarketsTab.tsx#DuplicateMarketPanel.

export interface ParsedOddsMovement {
  opening_odds: number | null;
  highest_odds: number | null;
  lowest_odds: number | null;
  closing_odds: number | null;
}

interface RawMovementPoint {
  t?: string;
  y?: string | number;
}

interface RawMovementEntry {
  moves?: RawMovementPoint[];
  open?: RawMovementPoint;
  highest?: RawMovementPoint;
  lowest?: RawMovementPoint;
}

function toNumber(value: string | number | undefined | null): number | null {
  if (value == null) return null;
  const n = Number(value);
  return Number.isFinite(n) ? n : null;
}

// Aceita tanto o envelope completo ({generated_at, data: {...}}) quanto só o objeto `data` colado
// isoladamente — o admin pode copiar de qualquer um dos dois níveis no painel Preview do DevTools.
// Também aceita o objeto já decodificado diretamente (não uma string) — usado pela coleta
// automática (scraper/oddspedia/), que já recebe o JSON parseado do fetch() feito na página, sem
// precisar dar stringify só pra este parser fazer o parse de novo.
export function parseOddspediaOddsMovements(raw: string | object): ParsedOddsMovement[] {
  let json: unknown;
  if (typeof raw === 'object' && raw !== null) {
    json = raw;
  } else {
    try {
      json = JSON.parse(raw as string);
    } catch {
      throw new Error('JSON inválido — confira se colou o conteúdo completo da resposta.');
    }
  }

  const data = (json as { data?: unknown })?.data ?? json;
  if (typeof data !== 'object' || data === null) {
    throw new Error('Formato não reconhecido — esperado um objeto com as seleções (ex.: "1", "2", "3").');
  }

  const keys = Object.keys(data as Record<string, unknown>)
    .filter(k => /^\d+$/.test(k))
    .sort((a, b) => Number(a) - Number(b));
  if (keys.length === 0) {
    throw new Error('Nenhuma seleção encontrada no JSON colado (esperado chaves numéricas "1", "2"...).');
  }

  return keys.map(key => {
    const entry = (data as Record<string, RawMovementEntry>)[key] ?? {};
    const moves = Array.isArray(entry.moves) ? entry.moves : [];
    const lastMove = moves[moves.length - 1];
    return {
      opening_odds: toNumber(entry.open?.y),
      highest_odds: toNumber(entry.highest?.y),
      lowest_odds: toNumber(entry.lowest?.y),
      closing_odds: toNumber(lastMove?.y) ?? latestOf(entry),
    };
  });
}

// Data no formato "2026-01-28 21:37:56" (sem "T") — trocar o espaço já basta pro parser nativo
// aceitar; só a ordenação RELATIVA entre os três pontos importa aqui, então um eventual desvio
// de fuso não muda qual é o mais recente.
function toTimestamp(t: string | undefined): number {
  if (!t) return -Infinity;
  const ms = Date.parse(t.includes('T') ? t : t.replace(' ', 'T'));
  return Number.isFinite(ms) ? ms : -Infinity;
}

// Quando não vem histórico de movimentos passo a passo (`moves: []`) — visto ao vivo em
// partidas mais antigas, o Oddspedia continua mandando abertura/máxima/mínima com timestamp
// próprio, só não guarda mais a lista de movimentos — o fechamento de fato é o mais recente dos
// três por data, não necessariamente a "máxima": um jogo pode fechar caindo da máxima até um
// valor mais baixo depois, e nesse caso a mínima (se for a mais recente) é que reflete o
// fechamento real, igual o próprio Oddspedia mostra no card "@ X.XX" da partida.
function latestOf(entry: RawMovementEntry): number | null {
  const candidates: RawMovementPoint[] = [entry.open, entry.highest, entry.lowest].filter(
    (p): p is RawMovementPoint => p != null,
  );
  if (candidates.length === 0) return null;
  const latest = candidates.reduce((best, cur) =>
    toTimestamp(cur.t) > toTimestamp(best.t) ? cur : best,
  );
  return toNumber(latest.y);
}
