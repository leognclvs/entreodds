import { useMemo } from "react";

import { KnockoutBracket } from "@/components/stats/KnockoutBracket";
import type { Bracket, BracketBlock, BracketRound, BracketTree, MatchListItem } from "@/types/catalog";

/** Agrupa os jogos de um mesmo confronto (mesmo par de times) em ida e volta, na ordem da data. */
function confrontos(partidas: MatchListItem[]): MatchListItem[][] {
  const mapa = new Map<string, MatchListItem[]>();
  for (const m of [...partidas].sort((a, b) => a.date.localeCompare(b.date))) {
    const chave = [m.home_team ?? m.home_team_name, m.away_team ?? m.away_team_name].sort().join("|");
    mapa.set(chave, [...(mapa.get(chave) ?? []), m]);
  }
  return Array.from(mapa.values());
}

/** Um confronto de ida e volta no formato dos blocos da chave: agregado, quem avançou (pelo agregado ou pelos pênaltis) e os jogos. */
function paraBloco(jogos: MatchListItem[], ordem: number): BracketBlock {
  const primeiro = jogos[0];
  const times = [
    { id: primeiro.home_team, nome: primeiro.home_team_name, logo: primeiro.home_team_logo },
    { id: primeiro.away_team, nome: primeiro.away_team_name, logo: primeiro.away_team_logo },
  ];
  const jogados = jogos.filter((j) => j.status !== "scheduled");
  const gols = times.map((t) => jogados.reduce((soma, j) => soma + ((j.home_team ?? j.home_team_name) === (t.id ?? t.nome) ? j.home_score : j.away_score), 0));
  const encerrado = jogos.every((j) => j.status === "finished");
  let vencedor = -1;
  if (encerrado) {
    if (gols[0] !== gols[1]) vencedor = gols[0] > gols[1] ? 0 : 1;
    else {
      const decisivo = [...jogos].reverse().find((j) => j.home_penalties != null && j.away_penalties != null);
      if (decisivo) {
        const casaPrimeiro = (decisivo.home_team ?? decisivo.home_team_name) === (times[0].id ?? times[0].nome);
        const [p0, p1] = casaPrimeiro ? [decisivo.home_penalties!, decisivo.away_penalties!] : [decisivo.away_penalties!, decisivo.home_penalties!];
        if (p0 !== p1) vencedor = p0 > p1 ? 0 : 1;
      }
    }
  }
  return {
    id: null,
    order: ordem,
    finished: encerrado,
    in_progress: jogos.some((j) => j.status === "live"),
    legs: jogos.length,
    aggregate: jogados.length > 0 ? { home: gols[0], away: gols[1] } : null,
    participants: times.map((t, i) => ({ team_id: t.id, name: t.nome, logo: t.logo ?? null, winner: vencedor === i, source_block_id: null })),
    events: jogos.map((j) => j.id),
    starts_at: primeiro.date,
  };
}

/** Aba "Playoffs": repescagens de acesso e de rebaixamento, no mesmo formato de chaveamento (confrontos com ida e volta). */
export function Playoffs({ partidas }: { partidas: MatchListItem[] }) {
  const chave = useMemo<Bracket>(() => {
    const porTipo = new Map<string, Map<string, MatchListItem[]>>();
    for (const m of partidas) {
      const [tipo, fase = "Confrontos"] = (m.stage ?? "Playoffs").split(" · ");
      const fases = porTipo.get(tipo) ?? new Map<string, MatchListItem[]>();
      fases.set(fase, [...(fases.get(fase) ?? []), m]);
      porTipo.set(tipo, fases);
    }
    const arvores: BracketTree[] = Array.from(porTipo, ([tipo, fases]) => {
      const rounds: BracketRound[] = Array.from(fases, ([nome, jogos], i) => ({
        id: i + 1,
        order: i + 1,
        type: null,
        name: nome,
        blocks: confrontos(jogos).map((c, k) => paraBloco(c, k + 1)),
      })).sort((a, b) => (a.blocks[0]?.starts_at ?? "").localeCompare(b.blocks[0]?.starts_at ?? ""));
      return { name: tipo, title: tipo, kind: "playoffs", rounds };
    });
    return { name: "Playoffs", rounds: arvores[0]?.rounds ?? [], trees: arvores };
  }, [partidas]);
  const jogos = useMemo(() => new Map(partidas.map((m) => [m.id, m])), [partidas]);
  return <KnockoutBracket bracket={chave} jogos={jogos} />;
}
