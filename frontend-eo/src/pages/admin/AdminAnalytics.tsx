import { clsx } from "clsx";
import { useMemo, useState } from "react";

import { TeamLogo } from "@/components/ui/TeamLogo";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import {
  useSmCompetitions,
  useSmFixtureH2H,
  useSmFixtureOdds,
  useSmFixturePredictions,
  useSmFixtures,
  useSmStandings,
  type SmOddsMarket,
} from "@/hooks/useSportmonks";
import { formatDataHoraBR } from "@/lib/format";
import type { MatchPrediction } from "@/types/predictions";

/* ── helpers ──────────────────────────────────────────────────────────────── */

/** Odds decimais → probabilidade implícita, já sem a margem da casa (normalizada). */
function probsImplicitas(odds: (number | null)[]): (number | null)[] {
  const inv = odds.map((o) => (o && o > 1 ? 1 / o : null));
  const soma = inv.reduce<number>((s, p) => s + (p ?? 0), 0);
  if (soma <= 0) return odds.map(() => null);
  return inv.map((p) => (p == null ? null : p / soma));
}

function selOdd(m: SmOddsMarket | undefined, re: RegExp, total?: number): number | null {
  const s = m?.bookmakers[0]?.selections.find(
    (x) => x.label != null && re.test(x.label) && (total == null || Number(x.total) === total),
  );
  const v = s?.value != null ? Number(s.value) : NaN;
  return Number.isFinite(v) ? v : null;
}

/** Pra mercados cujo rótulo embute os nomes dos times (Dupla Chance da bet365: "Draw or Flamengo") — acha a seleção que contém TODOS os pedaços dados. */
function selOddContendo(m: SmOddsMarket | undefined, pedacos: string[]): number | null {
  const s = m?.bookmakers[0]?.selections.find((x) => {
    const label = (x.label ?? "").toLowerCase();
    return pedacos.every((p) => label.includes(p.toLowerCase()));
  });
  const v = s?.value != null ? Number(s.value) : NaN;
  return Number.isFinite(v) ? v : null;
}

function mercado(markets: SmOddsMarket[] | undefined, re: RegExp) {
  return markets?.find((m) => re.test(m.name));
}

function predProb(pred: MatchPrediction | undefined, mercadoRe: RegExp, labelRe: RegExp): number | null {
  const mk = pred?.markets.find((m) => mercadoRe.test(m.name));
  const o = mk?.outcomes.find((x) => labelRe.test(x.label));
  return o ? o.probability : null;
}

/**
 * Monta as 2 linhas de "mais/menos de X.5 gols". A bet365 só bota a linha
 * "principal" (2.5) no mercado "Goals Over/Under" — as outras vivem em
 * "Alternative Total Goals" (mesma bet365, só outro nome de mercado).
 */
function makeOverUnder(markets: SmOddsMarket[] | undefined, prediction: MatchPrediction | undefined, total: 1.5 | 2.5 | 3.5): LinhaValor[] {
  const m = mercado(markets, total === 2.5 ? /^goals over\/under$/i : /^alternative total goals$/i);
  const oddsArr = [selOdd(m, /^(over|mais|acima)$/i, total), selOdd(m, /^(under|menos|abaixo)$/i, total)];
  const [po, pu] = probsImplicitas(oddsArr);
  const t = String(total).replace(".", ",");
  return [
    { label: `Mais de ${t} gols`, odd: oddsArr[0], implicita: po, prevista: predProb(prediction, new RegExp(`${total}`.replace(".", "\\.") + " gols", "i"), /sim/i) },
    { label: `Menos de ${t} gols`, odd: oddsArr[1], implicita: pu, prevista: predProb(prediction, new RegExp(`${total}`.replace(".", "\\.") + " gols", "i"), /n[ãa]o/i) },
  ];
}

interface LinhaValor {
  label: string;
  odd: number | null;
  implicita: number | null;
  prevista: number | null;
}

function edge(l: LinhaValor): number | null {
  if (l.prevista == null || l.implicita == null) return null;
  return l.prevista - l.implicita;
}

/* ── linha de mercado ─────────────────────────────────────────────────────── */

function TabelaValor({ titulo, linhas }: { titulo: string; linhas: LinhaValor[] }) {
  if (linhas.every((l) => l.odd == null && l.prevista == null)) return null;
  return (
    <div className="border border-stone-200">
      <p className="border-b border-stone-100 bg-stone-50 px-3 py-2 text-xs font-bold text-stone-900">{titulo}</p>
      <table className="w-full text-sm">
        <thead>
          <tr className="text-[10px] font-bold tracking-wider text-stone-400 uppercase">
            <th className="py-1.5 pl-3 text-left">Seleção</th>
            <th className="py-1.5 text-center">Odd bet365</th>
            <th className="py-1.5 text-center">Prob. casa</th>
            <th className="py-1.5 text-center">Prob. SportMonks</th>
            <th className="py-1.5 pr-3 text-center">Edge</th>
          </tr>
        </thead>
        <tbody>
          {linhas.map((l) => {
            const e = edge(l);
            const valor = e != null && e >= 0.03;
            return (
              <tr key={l.label} className={clsx("border-t border-stone-100", valor && "bg-emerald-50")}>
                <td className="py-2 pl-3 font-semibold text-stone-800">{l.label}</td>
                <td className="py-2 text-center font-mono">{l.odd?.toFixed(2) ?? "–"}</td>
                <td className="py-2 text-center text-stone-500">
                  {l.implicita != null ? `${(l.implicita * 100).toFixed(0)}%` : "–"}
                </td>
                <td className="py-2 text-center text-stone-500">
                  {l.prevista != null ? `${(l.prevista * 100).toFixed(0)}%` : "–"}
                </td>
                <td
                  className={clsx(
                    "py-2 pr-3 text-center font-mono font-bold",
                    e == null ? "text-stone-300" : e >= 0.03 ? "text-emerald-700" : e <= -0.03 ? "text-red-600" : "text-stone-400",
                  )}
                >
                  {e == null ? "–" : `${e > 0 ? "+" : ""}${(e * 100).toFixed(1)}%`}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

/**
 * Lista TODOS os mercados da bet365 pra uma partida (a SportMonks costuma
 * trazer ~120), num contêiner com scroll pra não virar uma página infinita.
 * Sem comparação com a SportMonks aqui — é só probabilidade implícita
 * (1/odd), CRUA, por seleção; os mercados com previsão comparável já
 * ganharam sua própria tabela com edge acima.
 */
function TodosOsMercados({ markets }: { markets: SmOddsMarket[] }) {
  if (markets.length === 0) return null;
  return (
    <div className="border border-stone-200">
      <p className="border-b border-stone-100 bg-stone-50 px-3 py-2 text-xs font-bold text-stone-900">
        Todos os mercados da bet365 ({markets.length})
      </p>
      <div className="max-h-[36rem] divide-y divide-stone-100 overflow-y-auto">
        {markets.map((m) => (
          <div key={m.id} className="px-3 py-2.5">
            <p className="mb-1.5 text-xs font-semibold text-stone-700">{m.name}</p>
            <div className="flex flex-wrap gap-1.5">
              {(m.bookmakers[0]?.selections ?? []).map((s, i) => {
                const odd = s.value != null ? Number(s.value) : null;
                const prob = odd && odd > 1 ? 1 / odd : null;
                const rotulo = [s.label, s.total, s.handicap].filter(Boolean).join(" ");
                return (
                  <span
                    key={i}
                    className={clsx(
                      "flex items-center gap-1.5 border px-2 py-1 text-xs",
                      s.suspended ? "border-stone-100 text-stone-300 line-through" : "border-stone-200",
                    )}
                  >
                    <span className="text-stone-600">{rotulo}</span>
                    <span className="font-mono font-bold text-stone-900">{odd != null ? odd.toFixed(2) : "–"}</span>
                    {prob != null && <span className="text-stone-400">{(prob * 100).toFixed(0)}%</span>}
                  </span>
                );
              })}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

/* ── painel de análise de uma partida ─────────────────────────────────────── */

function AnalisePartida({
  fixtureId,
  homeName,
  awayName,
  formaHome,
  formaAway,
}: {
  fixtureId: string;
  homeName: string;
  awayName: string;
  formaHome?: string;
  formaAway?: string;
}) {
  const { data: odds, isLoading: co } = useSmFixtureOdds(fixtureId);
  const { data: pred, isLoading: cp } = useSmFixturePredictions(fixtureId);
  const { data: h2h } = useSmFixtureH2H(fixtureId);

  const markets = odds?.data.markets;
  const prediction = pred?.data;

  const resultado = useMemo<LinhaValor[]>(() => {
    const m = mercado(markets, /^full\s*time result$/i);
    const oddsArr = [selOdd(m, /^(home|1|casa)$/i), selOdd(m, /^(draw|x|empate)$/i), selOdd(m, /^(away|2|fora)$/i)];
    const [pi1, pix, pi2] = probsImplicitas(oddsArr);
    return [
      { label: `Vitória ${homeName}`, odd: oddsArr[0], implicita: pi1, prevista: predProb(prediction, /resultado final/i, /casa/i) },
      { label: "Empate", odd: oddsArr[1], implicita: pix, prevista: predProb(prediction, /resultado final/i, /empate/i) },
      { label: `Vitória ${awayName}`, odd: oddsArr[2], implicita: pi2, prevista: predProb(prediction, /resultado final/i, /fora/i) },
    ];
  }, [markets, prediction, homeName, awayName]);

  const duplaChance = useMemo<LinhaValor[]>(() => {
    const m = mercado(markets, /^double chance$/i);
    const oddsArr = [
      selOddContendo(m, [homeName, "draw"]),
      selOddContendo(m, [homeName, awayName]),
      selOddContendo(m, ["draw", awayName]),
    ];
    const [p1, p2, p3] = probsImplicitas(oddsArr);
    return [
      { label: `${homeName} ou empate`, odd: oddsArr[0], implicita: p1, prevista: predProb(prediction, /dupla chance/i, /casa ou empate/i) },
      { label: `${homeName} ou ${awayName}`, odd: oddsArr[1], implicita: p2, prevista: predProb(prediction, /dupla chance/i, /casa ou fora/i) },
      { label: `Empate ou ${awayName}`, odd: oddsArr[2], implicita: p3, prevista: predProb(prediction, /dupla chance/i, /empate ou fora/i) },
    ];
  }, [markets, prediction, homeName, awayName]);

  const gols15 = useMemo<LinhaValor[]>(() => makeOverUnder(markets, prediction, 1.5), [markets, prediction]);
  const gols25 = useMemo<LinhaValor[]>(() => makeOverUnder(markets, prediction, 2.5), [markets, prediction]);
  const gols35 = useMemo<LinhaValor[]>(() => makeOverUnder(markets, prediction, 3.5), [markets, prediction]);

  const btts = useMemo<LinhaValor[]>(() => {
    const m = mercado(markets, /^both teams to score$/i);
    const oddsArr = [selOdd(m, /^(yes|sim)$/i), selOdd(m, /^(no|n[ãa]o)$/i)];
    const [py, pn] = probsImplicitas(oddsArr);
    return [
      { label: "Ambas marcam: Sim", odd: oddsArr[0], implicita: py, prevista: predProb(prediction, /ambas marcam/i, /sim/i) },
      { label: "Ambas marcam: Não", odd: oddsArr[1], implicita: pn, prevista: predProb(prediction, /ambas marcam/i, /n[ãa]o/i) },
    ];
  }, [markets, prediction]);

  const primeiroTempo = useMemo<LinhaValor[]>(() => {
    const m = mercado(markets, /^half time result$/i);
    const oddsArr = [selOdd(m, /^(home|1|casa)$/i), selOdd(m, /^(draw|x|empate)$/i), selOdd(m, /^(away|2|fora)$/i)];
    const [pi1, pix, pi2] = probsImplicitas(oddsArr);
    return [
      { label: `${homeName} vence o 1º tempo`, odd: oddsArr[0], implicita: pi1, prevista: predProb(prediction, /1º tempo/i, /casa/i) },
      { label: "Empate no 1º tempo", odd: oddsArr[1], implicita: pix, prevista: predProb(prediction, /1º tempo/i, /empate/i) },
      { label: `${awayName} vence o 1º tempo`, odd: oddsArr[2], implicita: pi2, prevista: predProb(prediction, /1º tempo/i, /fora/i) },
    ];
  }, [markets, prediction, homeName, awayName]);

  const marcaPrimeiro = useMemo<LinhaValor[]>(() => {
    const m = mercado(markets, /^first team to score$/i);
    const oddsArr = [selOdd(m, /^1$/i), selOdd(m, /^2$/i), selOdd(m, /^no goals$/i)];
    const [p1, p2, p3] = probsImplicitas(oddsArr);
    return [
      { label: `${homeName} marca primeiro`, odd: oddsArr[0], implicita: p1, prevista: predProb(prediction, /marca primeiro/i, /casa/i) },
      { label: `${awayName} marca primeiro`, odd: oddsArr[1], implicita: p2, prevista: predProb(prediction, /marca primeiro/i, /fora/i) },
      { label: "Nenhum gol", odd: oddsArr[2], implicita: p3, prevista: predProb(prediction, /marca primeiro/i, /empate/i) },
    ];
  }, [markets, prediction, homeName, awayName]);

  if (co || cp) return <LoadingState />;

  const semDados = !markets?.length && !prediction;
  if (semDados) {
    return <EmptyState title="Sem odds/previsões" description="A SportMonks ainda não publicou dados de aposta para esta partida." />;
  }

  const retro = h2h?.data.retrospecto;

  return (
    <div className="space-y-5">
      {prediction && (
        <div className="flex items-center justify-center gap-8 border border-stone-200 py-4 text-center">
          <div>
            <p className="text-xs font-bold text-stone-900">{homeName}</p>
            <p className="font-mono text-2xl font-black">{prediction.lambda_home.toFixed(2)}</p>
            <p className="text-[10px] tracking-wider text-stone-400 uppercase">Gols esperados</p>
          </div>
          <div className="text-stone-300">×</div>
          <div>
            <p className="text-xs font-bold text-stone-900">{awayName}</p>
            <p className="font-mono text-2xl font-black">{prediction.lambda_away.toFixed(2)}</p>
            <p className="text-[10px] tracking-wider text-stone-400 uppercase">Gols esperados</p>
          </div>
        </div>
      )}

      <p className="text-xs text-stone-500">
        <span className="mr-1 inline-block h-2.5 w-2.5 bg-emerald-100 align-middle" /> linha verde = a probabilidade da
        SportMonks é ao menos 3 p.p. maior que a implícita na odd da bet365 (possível valor).
      </p>

      <TabelaValor titulo="Resultado final (1X2)" linhas={resultado} />
      <TabelaValor titulo="Dupla chance" linhas={duplaChance} />
      <TabelaValor titulo="Total de gols (1.5)" linhas={gols15} />
      <TabelaValor titulo="Total de gols (2.5)" linhas={gols25} />
      <TabelaValor titulo="Total de gols (3.5)" linhas={gols35} />
      <TabelaValor titulo="Ambas as equipes marcam" linhas={btts} />
      <TabelaValor titulo="Resultado do 1º tempo" linhas={primeiroTempo} />
      <TabelaValor titulo="Quem marca primeiro" linhas={marcaPrimeiro} />

      <TodosOsMercados markets={markets ?? []} />

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="border border-stone-200 p-3">
          <p className="mb-2 text-xs font-bold text-stone-900">Forma recente</p>
          <FormaLinha nome={homeName} forma={formaHome} />
          <FormaLinha nome={awayName} forma={formaAway} />
        </div>
        {retro && (
          <div className="border border-stone-200 p-3">
            <p className="mb-2 text-xs font-bold text-stone-900">Confronto direto (pontos)</p>
            <div className="flex justify-between text-sm">
              <span className="text-stone-600">{homeName}</span>
              <span className="font-mono font-bold">{retro.pontos[homeName] ?? 0}</span>
            </div>
            <div className="flex justify-between text-sm">
              <span className="text-stone-600">{awayName}</span>
              <span className="font-mono font-bold">{retro.pontos[awayName] ?? 0}</span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

function FormaLinha({ nome, forma }: { nome: string; forma?: string }) {
  return (
    <div className="mb-1 flex items-center justify-between gap-2 text-sm">
      <span className="truncate text-stone-600">{nome}</span>
      <span className="flex gap-0.5">
        {(forma ?? "").slice(-5).split("").map((c, i) => (
          <span
            key={i}
            className={clsx(
              "flex h-4 w-4 items-center justify-center text-[10px] font-bold text-white",
              c === "W" ? "bg-emerald-600" : c === "L" ? "bg-red-500" : "bg-stone-400",
            )}
          >
            {c === "W" ? "V" : c === "L" ? "D" : "E"}
          </span>
        ))}
        {!forma && <span className="text-xs text-stone-300">sem dados</span>}
      </span>
    </div>
  );
}

/* ── página ───────────────────────────────────────────────────────────────── */

export default function AdminAnalytics() {
  const { data: competicoes } = useSmCompetitions();
  const [slug, setSlug] = useState<string>();
  const [fixtureId, setFixtureId] = useState<string>();

  // A tela só puxa os PRÓXIMOS jogos, então usa sempre a temporada mais
  // recente rastreada de cada campeonato (`seasons[0]`) — não precisa
  // agregar por temporada como a tela de Estatísticas.
  const ligaAtual = competicoes?.flatMap((c) => c.seasons).find((l) => l.slug === slug);
  const { data: fixtures, isLoading: cf } = useSmFixtures(slug);
  const { data: standings } = useSmStandings(slug);

  const proximas = useMemo(() => {
    const agora = Date.now();
    return (fixtures?.data ?? [])
      .filter((m) => m.status === "live" || (m.status === "scheduled" && new Date(m.date).getTime() >= agora - 3 * 3600_000))
      .sort((a, b) => a.date.localeCompare(b.date))
      .slice(0, 20);
  }, [fixtures]);

  const selecionada = proximas.find((m) => m.id === fixtureId);
  const formaDe = (name?: string) => standings?.data.find((s) => s.team_name === name)?.form;

  return (
    <div>
      <div className="mb-6">
        <h2 className="font-serif text-2xl font-bold text-stone-900">Central de Análises — Apostas</h2>
        <p className="text-sm text-stone-500">
          Escolha um jogo e compare a probabilidade da SportMonks com a odd da bet365 para achar valor.
        </p>
      </div>

      <div className="mb-5 flex flex-wrap gap-2">
        {(competicoes ?? []).map((c) => {
          const atual = c.seasons[0];
          const ativo = c.seasons.some((s) => s.slug === slug);
          return (
            <button
              key={c.sm_league_id}
              onClick={() => {
                setSlug(atual.slug);
                setFixtureId(undefined);
              }}
              className={clsx(
                "flex items-center gap-1.5 border px-3 py-1.5 text-xs font-semibold",
                ativo ? "border-stone-900 bg-stone-900 text-paper" : "border-stone-200 text-stone-600 hover:border-stone-400",
              )}
            >
              <TeamLogo name={c.name} logoUrl={c.logo} size={16} />
              {c.name}
            </button>
          );
        })}
      </div>

      {!slug && <EmptyState title="Escolha um campeonato" />}

      {slug && (
        <div className="grid gap-6 lg:grid-cols-[20rem_1fr]">
          <div className="min-w-0">
            <p className="mb-2 text-xs font-bold tracking-wider text-stone-400 uppercase">
              {ligaAtual?.name} · próximos jogos
            </p>
            {cf ? (
              <LoadingState />
            ) : proximas.length === 0 ? (
              <p className="text-sm text-stone-400">Nenhum jogo próximo.</p>
            ) : (
              <div className="space-y-1">
                {proximas.map((m) => (
                  <button
                    key={m.id}
                    onClick={() => setFixtureId(m.id)}
                    className={clsx(
                      "flex w-full flex-col gap-0.5 border px-3 py-2 text-left text-sm",
                      fixtureId === m.id ? "border-stone-900 bg-stone-50" : "border-stone-200 hover:border-stone-400",
                    )}
                  >
                    <span className="flex items-center justify-between gap-2">
                      <span className="truncate font-semibold text-stone-800">
                        {m.home_team_name} × {m.away_team_name}
                      </span>
                      {m.status === "live" && <span className="shrink-0 text-[10px] font-bold text-red-600">AO VIVO</span>}
                    </span>
                    <span className="text-[11px] text-stone-400">
                      {m.status === "live" ? `${m.home_score} - ${m.away_score}` : formatDataHoraBR(m.date)}
                    </span>
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="min-w-0">
            {!selecionada ? (
              <EmptyState title="Escolha um jogo na lista" />
            ) : (
              <>
                <div className="mb-4 border-b border-stone-200 pb-3">
                  <p className="font-serif text-lg font-bold text-stone-900">
                    {selecionada.home_team_name} × {selecionada.away_team_name}
                  </p>
                  <p className="text-xs text-stone-500">
                    {selecionada.competition_name} · {formatDataHoraBR(selecionada.date)} (Brasília)
                  </p>
                </div>
                <AnalisePartida
                  fixtureId={selecionada.id}
                  homeName={selecionada.home_team_name}
                  awayName={selecionada.away_team_name}
                  formaHome={formaDe(selecionada.home_team_name)}
                  formaAway={formaDe(selecionada.away_team_name)}
                />
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
