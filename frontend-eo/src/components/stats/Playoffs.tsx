import { useMemo } from "react";

import { KnockoutBracket } from "@/components/stats/KnockoutBracket";
import { TeamLogo } from "@/components/ui/TeamLogo";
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

interface Time {
  id: string | null;
  nome: string;
  logo?: string | null;
}

/** Resultado de um confronto de ida e volta: pontos, saldo, quem tinha a vantagem do empate e quem passou. */
interface Resultado {
  times: [Time, Time];
  gols: [number, number];
  pontos: [number, number];
  encerrado: boolean;
  /** Vantagem do empate (regra por pontos/campanha): o clube de melhor campanha, que decide o jogo de volta em casa. */
  vantagem: 0 | 1 | null;
  /** Quem passou (índice) e por qual critério; null se ainda não definido. */
  vencedor: 0 | 1 | null;
  criterio: "pontos" | "saldo" | "vantagem" | "agregado" | "penaltis" | null;
}

const mesmoTime = (m: MatchListItem, lado: "home" | "away", t: Time) => (lado === "home" ? (m.home_team ?? m.home_team_name) : (m.away_team ?? m.away_team_name)) === (t.id ?? t.nome);

function resolver(jogos: MatchListItem[], regra: string | null | undefined): Resultado {
  const primeiro = jogos[0];
  const times: [Time, Time] = [
    { id: primeiro.home_team, nome: primeiro.home_team_name, logo: primeiro.home_team_logo },
    { id: primeiro.away_team, nome: primeiro.away_team_name, logo: primeiro.away_team_logo },
  ];
  const jogados = jogos.filter((j) => j.status !== "scheduled");
  const gols: [number, number] = [0, 0];
  const pontos: [number, number] = [0, 0];
  for (const j of jogados) {
    const g = times.map((t) => (mesmoTime(j, "home", t) ? j.home_score : j.away_score));
    gols[0] += g[0];
    gols[1] += g[1];
    if (g[0] > g[1]) pontos[0] += 3;
    else if (g[1] > g[0]) pontos[1] += 3;
    else {
      pontos[0] += 1;
      pontos[1] += 1;
    }
  }
  const encerrado = jogos.every((j) => j.status === "finished");
  // Regulamento: o clube de melhor campanha faz o jogo de volta em casa — é quem leva a vantagem do empate.
  const ultimo = jogos[jogos.length - 1];
  const vantagem: 0 | 1 | null = regra === "pontos_campanha" && jogos.length > 1 ? (mesmoTime(ultimo, "home", times[0]) ? 0 : 1) : null;

  let vencedor: 0 | 1 | null = null;
  let criterio: Resultado["criterio"] = null;
  if (encerrado) {
    if (regra === "pontos_campanha") {
      if (pontos[0] !== pontos[1]) [vencedor, criterio] = [pontos[0] > pontos[1] ? 0 : 1, "pontos"];
      else if (gols[0] !== gols[1]) [vencedor, criterio] = [gols[0] > gols[1] ? 0 : 1, "saldo"];
      else if (vantagem !== null) [vencedor, criterio] = [vantagem, "vantagem"];
    } else if (gols[0] !== gols[1]) {
      [vencedor, criterio] = [gols[0] > gols[1] ? 0 : 1, "agregado"];
    } else {
      const decisivo = [...jogos].reverse().find((j) => j.home_penalties != null && j.away_penalties != null);
      if (decisivo) {
        const casaPrimeiro = mesmoTime(decisivo, "home", times[0]);
        const [p0, p1] = casaPrimeiro ? [decisivo.home_penalties!, decisivo.away_penalties!] : [decisivo.away_penalties!, decisivo.home_penalties!];
        if (p0 !== p1) [vencedor, criterio] = [p0 > p1 ? 0 : 1, "penaltis"];
      }
    }
  }
  return { times, gols, pontos, encerrado, vantagem, vencedor, criterio };
}

/** Um confronto de ida e volta no formato dos blocos da chave (o total do cartão é de gols; os pontos aparecem na nota abaixo). */
function paraBloco(jogos: MatchListItem[], ordem: number, r: Resultado): BracketBlock {
  const jogados = jogos.some((j) => j.status !== "scheduled");
  const total = r.gols;
  return {
    id: null,
    order: ordem,
    finished: r.encerrado,
    in_progress: jogos.some((j) => j.status === "live"),
    legs: jogos.length,
    aggregate: jogados ? { home: total[0], away: total[1] } : null,
    participants: r.times.map((t, i) => ({ team_id: t.id, name: t.nome, logo: t.logo ?? null, winner: r.vencedor === i, source_block_id: null })),
    events: jogos.map((j) => j.id),
    starts_at: jogos[0].date,
  };
}

function Nota({ r, porPontos }: { r: Resultado; porPontos: boolean }) {
  const [a, b] = r.times;
  const nome = (i: 0 | 1 | null) => (i === null ? null : r.times[i].nome);
  const explicacao = (() => {
    if (!r.encerrado) return "Confronto em andamento.";
    if (r.vencedor === null) return "Sem definição nos dados disponíveis.";
    if (r.criterio === "pontos") return `Venceu por pontos (${r.pontos[0]} x ${r.pontos[1]}); não precisou do desempate.`;
    if (r.criterio === "saldo") return `Empataram em pontos (${r.pontos[0]} x ${r.pontos[1]}) e passou pelo saldo de gols (${r.gols[0]} x ${r.gols[1]}).`;
    if (r.criterio === "vantagem") return `Empataram em pontos (${r.pontos[0]} x ${r.pontos[1]}) e no saldo de gols (${r.gols[0] - r.gols[1]}); passou o clube de melhor campanha, que tinha a vantagem do empate.`;
    if (r.criterio === "penaltis") return "Empate no agregado; decidido nos pênaltis.";
    return `Venceu no agregado (${r.gols[0]} x ${r.gols[1]}).`;
  })();
  return (
    <li className="border border-stone-200 bg-paper px-4 py-3 text-sm">
      <p className="mb-2 flex items-center gap-2 font-semibold text-stone-900">
        <TeamLogo name={a.nome} logoUrl={a.logo ?? undefined} size={18} /> {a.nome} <span className="font-normal text-stone-400">x</span> <TeamLogo name={b.nome} logoUrl={b.logo ?? undefined} size={18} /> {b.nome}
      </p>
      <dl className="grid gap-x-6 gap-y-1 text-stone-600 sm:grid-cols-[auto_1fr]">
        {porPontos && (
          <>
            <dt className="text-stone-400">Pontos nos dois jogos</dt>
            <dd>{a.nome} {r.pontos[0]} · {b.nome} {r.pontos[1]}</dd>
          </>
        )}
        {r.vantagem !== null && (
          <>
            <dt className="text-stone-400">Vantagem do empate</dt>
            <dd className="font-semibold text-stone-900">{nome(r.vantagem)} <span className="font-normal text-stone-500">(melhor campanha; decidiu em casa)</span></dd>
          </>
        )}
        <dt className="text-stone-400">Passou</dt>
        <dd className="font-semibold text-stone-900">{nome(r.vencedor) ?? "—"}</dd>
        <dt className="text-stone-400">Como</dt>
        <dd>{explicacao}</dd>
      </dl>
    </li>
  );
}

/** Aba "Playoffs": repescagens de acesso e de rebaixamento, no formato de chaveamento, com a regra de desempate explicada ao final. */
export function Playoffs({ partidas }: { partidas: MatchListItem[] }) {
  const { chave, notas } = useMemo(() => {
    const porTipo = new Map<string, Map<string, MatchListItem[]>>();
    for (const m of partidas) {
      const [tipo, fase = "Confrontos"] = (m.stage ?? "Playoffs").split(" · ");
      const fases = porTipo.get(tipo) ?? new Map<string, MatchListItem[]>();
      fases.set(fase, [...(fases.get(fase) ?? []), m]);
      porTipo.set(tipo, fases);
    }
    const notas: { tipo: string; fase: string; resultados: Resultado[] }[] = [];
    const arvores: BracketTree[] = Array.from(porTipo, ([tipo, fases]) => {
      const rounds: BracketRound[] = Array.from(fases, ([nome, jogos], i) => {
        const grupos = confrontos(jogos);
        const regra = jogos.find((j) => j.tie_rule)?.tie_rule ?? null;
        const resultados = grupos.map((g) => resolver(g, regra));
        if (regra) notas.push({ tipo, fase: nome, resultados });
        return { id: i + 1, order: i + 1, type: null, name: nome, blocks: grupos.map((g, k) => paraBloco(g, k + 1, resultados[k])) } as BracketRound;
      }).sort((a, b) => (a.blocks[0]?.starts_at ?? "").localeCompare(b.blocks[0]?.starts_at ?? ""));
      return { name: tipo, title: tipo, kind: "playoffs", rounds };
    });
    return { chave: { name: "Playoffs", rounds: arvores[0]?.rounds ?? [], trees: arvores } as Bracket, notas };
  }, [partidas]);
  const jogos = useMemo(() => new Map(partidas.map((m) => [m.id, m])), [partidas]);

  return (
    <div className="space-y-10">
      <KnockoutBracket bracket={chave} jogos={jogos} />
      {notas.map((n) => (
        <section key={`${n.tipo}-${n.fase}`} aria-label="Regra de desempate">
          <h3 className="mb-2 font-serif text-lg font-bold text-stone-900">Como a fase é decidida</h3>
          <p className="mb-4 max-w-3xl text-sm text-stone-600">
            Nos {n.tipo.toLowerCase()}, cada confronto é decidido por <strong>pontos nos dois jogos</strong> (vitória 3, empate 1), não pelo placar agregado. Persistindo o empate em pontos, vale o saldo de gols e,
            depois, a <strong>melhor posição na classificação final do campeonato</strong> — a vantagem do empate. O clube de melhor campanha também decide em casa (jogo de volta).
            <span className="text-stone-400"> Fonte: Regulamento Específico da Competição — Série D 2026 (CBF), arts. 17 e 21.</span>
          </p>
          <ul className="grid gap-3 md:grid-cols-2">
            {n.resultados.map((r) => (
              <Nota key={`${r.times[0].nome}-${r.times[1].nome}`} r={r} porPontos />
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}
