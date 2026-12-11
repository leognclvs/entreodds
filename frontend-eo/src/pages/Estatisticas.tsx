import { clsx } from "clsx";
import { useEffect, useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";

import { CompetitionSidebar } from "@/components/stats/CompetitionSidebar";
import { KnockoutBracket } from "@/components/stats/KnockoutBracket";
import { MatchesByRound } from "@/components/stats/MatchesByRound";
import { Playoffs } from "@/components/stats/Playoffs";
import { ScorersTable } from "@/components/stats/ScorersTable";
import { StandingsTable } from "@/components/stats/StandingsTable";
import { LeagueStandings } from "@/components/stats/LeagueStandings";
import { MixedStandings } from "@/components/stats/MixedStandings";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import type { TeamStanding } from "@/types/catalog";
import {
  useSofaBracket,
  useSofaFixtures,
  useSofaLeague,
  useSofaCompetitions, useSofaSeasonsDoCampeonato,
  useSofaStandings,
  useSofaTopScorers,
} from "@/hooks/useSofascore";

/** `classificacao` (pontos corridos), `fase:<nome>` (cada fase da competição), `chave`, `partidas` ou `artilheiros`. */
type Aba = string;

/** Uma fase da competição: uma tabela por grupo (com filtro quando há muitos grupos) ou a tabela única da fase. */
function StandingsPorGrupo({ standings }: { standings: TeamStanding[] }) {
  const grupos = Array.from(new Set(standings.map((s) => s.group ?? "")));
  const [escolhido, setEscolhido] = useState<string | null>(null);
  if (grupos.length <= 1) return <StandingsTable standings={standings} />;
  const visiveis = escolhido && grupos.includes(escolhido) ? [escolhido] : grupos;
  return (
    <div>
      {grupos.length > 4 && (
        <div className="mb-5 flex flex-wrap gap-1.5">
          {[null, ...grupos].map((g) => (
            <button
              key={g ?? "todos"}
              onClick={() => setEscolhido(g)}
              className={clsx(
                "border px-2.5 py-1 text-xs font-semibold",
                (escolhido ?? null) === g ? "border-stone-800 bg-stone-800 text-paper" : "border-stone-200 text-stone-600 hover:border-stone-400",
              )}
            >
              {g ? g.replace(/^Grupo /, "") : "Todos"}
            </button>
          ))}
        </div>
      )}
      <div className="space-y-8">
        {visiveis.map((grupo) => (
          <section key={grupo}>
            <h3 className="mb-2 font-serif text-lg font-bold text-stone-900">{grupo || "Demais"}</h3>
            <StandingsTable standings={standings.filter((s) => (s.group ?? "") === grupo)} />
          </section>
        ))}
      </div>
    </div>
  );
}

function Atualizacao({ fetchedAt, stale }: { fetchedAt: string | null; stale?: boolean }) {
  if (!fetchedAt || Number.isNaN(new Date(fetchedAt).getTime())) return <p className="mb-3 text-xs text-stone-500">Data de coleta indisponível.</p>;
  const quando = new Date(fetchedAt).toLocaleString("pt-BR", { timeZone: "America/Sao_Paulo", dateStyle: "short", timeStyle: "short" });
  return (
    <p className="mb-3 text-xs text-stone-500">
      Dados coletados em {quando} (Brasília).
      {stale && <span className="ml-1 text-amber-800">Esta seção pode estar desatualizada.</span>}
    </p>
  );
}

/**
 * Tela de Estatísticas: sidebar de campeonatos (`CompetitionSidebar`) +
 * painel com abas Classificação / Partidas. A fonte dos dados é o Sofascore,
 * via backend `apps.sofascore` (cache com TTL, atualiza sozinho). Cada
 * campeonato aqui é uma "liga rastreada" (`TrackedLeague`), cadastrada pelo
 * admin (Admin → Estatísticas).
 */
export default function Estatisticas() {
  const { competitionId: slug } = useParams<{ competitionId: string }>();
  const navigate = useNavigate();
  const [aba, setAba] = useState<Aba | null>(null);

  const league = useSofaLeague(slug);
  const { data: competicoes, isLoading: carregandoLigas, isError: erroLigas } = useSofaCompetitions();
  // Serie C/D: um item no menu, com um torneio por girone; esta é a família do campeonato aberto.
  const familia = competicoes?.find((c) => c.membros && c.slugs.includes(slug ?? ""));
  const temporadas = useSofaSeasonsDoCampeonato(slug);
  const { data: standings, isLoading: carregandoStandings, isError: erroStandings } = useSofaStandings(slug);
  const { data: fixtures, isLoading: carregandoFixtures, isError: erroFixtures } = useSofaFixtures(slug);
  const { data: scorers, isLoading: carregandoScorers, isError: erroScorers } = useSofaTopScorers(slug);
  const { data: chave } = useSofaBracket(slug);
  // Playoffs (de acesso ou de rebaixamento) têm menu próprio; o Chaveamento fica só com o mata-mata principal.
  const arvores = chave?.data?.trees ?? (chave?.data ? [{ name: chave.data.name, title: "", kind: "chave", rounds: chave.data.rounds }] : []);
  const arvoresChave = arvores.filter((t) => t.kind !== "playoffs" && t.rounds.some((r) => r.blocks.length > 0));
  const arvoresPlayoffs = arvores.filter((t) => t.kind === "playoffs" && t.rounds.some((r) => r.blocks.length > 0));
  const partidasPlayoffs = useMemo(() => (fixtures?.data ?? []).filter((m) => m.stage?.startsWith("Playoffs")), [fixtures]);
  const temChave = arvoresChave.length > 0;
  const temPlayoffs = arvoresPlayoffs.length > 0 || partidasPlayoffs.length > 0;
  const temClassificacao = Boolean(standings?.data?.length);

  useEffect(() => setAba(null), [slug]);

  // Fases da competição na ordem oficial (Primeira fase, Segunda fase…); pontos corridos não têm fases.
  const fases = useMemo(() => Array.from(new Set((standings?.data ?? []).map((s) => s.phase).filter((p): p is string => Boolean(p)))), [standings]);
  const abas: { id: Aba; label: string }[] = [
    ...(fases.length > 0
      ? fases.map((f) => ({ id: `fase:${f}`, label: f }))
      : temClassificacao || !temChave
        ? [{ id: "classificacao", label: "Classificação" }]
        : []),
    ...(temChave ? [{ id: "chave", label: fases.length > 0 ? "Chaveamento" : "Chave" }] : []),
    ...(temPlayoffs ? [{ id: "playoffs", label: "Playoffs" }] : []),
    { id: "partidas", label: "Partidas" },
    { id: "artilheiros", label: "Artilheiros" },
  ];
  const abaAtual = aba && abas.some((a) => a.id === aba) ? aba : abas[0].id;
  const faseAtual = abaAtual.startsWith("fase:") ? abaAtual.slice(5) : null;

  // Chaveamento: jogos por id (placar de cada partida de ida e volta).
  const jogos = useMemo(() => new Map((fixtures?.data ?? []).map((m) => [m.id, m])), [fixtures]);
  const playoffsDeOutraDivisao = arvoresPlayoffs.filter((t) => !t.rounds.some((r) => r.blocks.some((b) => b.events.some((e) => jogos.has(e)))));

  return (
    <div className="flex flex-col gap-8 sm:flex-row">
      <CompetitionSidebar selectedSlug={slug} />

      <div className="min-w-0 flex-1">
        {!slug && (
          <EmptyState
            title="Escolha um campeonato"
            description="Selecione um campeonato na lista ao lado para ver a tabela e as partidas."
          />
        )}

        {slug && !league && (carregandoLigas ? <LoadingState /> : <EmptyState title={erroLigas ? "Não foi possível carregar os campeonatos" : "Campeonato não encontrado"} description="Selecione um campeonato na lista ou tente carregar a página novamente." />)}

        {slug && league && (
          <div>
            <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <h2 className="font-serif text-2xl font-bold text-stone-900">{league.name}</h2>
              {temporadas && temporadas.length > 1 ? (
                <div className="flex flex-wrap gap-2">
                  {temporadas.map((t) => (
                    <button
                      key={t.slug}
                      onClick={() => navigate(`/estatisticas/${t.slug}`)}
                      className={clsx(
                        "border px-3 py-1 text-xs font-semibold uppercase",
                        t.slug === slug
                          ? "border-stone-800 bg-stone-800 text-paper"
                          : "border-stone-200 text-stone-600 hover:border-stone-400",
                      )}
                    >
                      {t.season_label}
                    </button>
                  ))}
                </div>
              ) : (
                <span className="text-xs font-semibold uppercase tracking-wider text-stone-500">
                  Temporada {league.season_label}
                </span>
              )}
            </div>

            {familia?.membros && (
              <div className="mb-4 flex flex-wrap gap-2" role="group" aria-label="Escolher girone">
                {familia.membros.map((m) => {
                  const ativo = m.slugs.includes(slug ?? "");
                  // Mantém a temporada ao trocar de girone; se o girone não a tiver, abre a mais recente.
                  const destino = m.seasons.find((t) => t.season_label === league.season_label) ?? m.seasons[0];
                  return (
                    <button
                      key={m.tournament_id}
                      type="button"
                      aria-pressed={ativo}
                      onClick={() => navigate(`/estatisticas/${destino.slug}`)}
                      className={clsx(
                        "rounded-full border px-3 py-1 text-xs font-semibold",
                        ativo ? "border-stone-900 bg-stone-900 text-paper" : "border-stone-200 text-stone-600 hover:border-stone-400",
                      )}
                    >
                      {m.rotulo}
                    </button>
                  );
                })}
              </div>
            )}

            <div className="mb-6 flex gap-1 overflow-x-auto border-b border-stone-200">
              {abas.map((item) => (
                <button
                  key={item.id}
                  onClick={() => setAba(item.id)}
                  className={clsx(
                    "px-4 py-2 text-sm font-semibold uppercase",
                    abaAtual === item.id
                      ? "border-b-2 border-stone-900 text-stone-900"
                      : "text-stone-400 hover:text-stone-700",
                  )}
                >
                  {item.label}
                </button>
              ))}
            </div>

            {(abaAtual === "classificacao" || faseAtual) &&
              (carregandoStandings ? (
                <LoadingState />
              ) : erroStandings ? (
                <p role="alert" className="border border-stone-200 p-4 text-sm text-stone-500">Não foi possível carregar a classificação. Atualize a página ou tente novamente em instantes.</p>
              ) : !standings || standings.data.length === 0 ? (
                <EmptyState title="Classificação indisponível para esta temporada" />
              ) : (
                <>
                  <Atualizacao fetchedAt={standings.fetched_at} stale={standings.stale} />
                  {faseAtual && league.mixed_projection && faseAtual === fases[0] ? (
                    // Campeonato misto: a primeira fase ganha o botão de probabilidades (projeção do torneio inteiro).
                    <MixedStandings key={`${slug}:${faseAtual}`} slug={slug}>
                      <StandingsPorGrupo standings={standings.data.filter((s) => s.phase === faseAtual)} />
                    </MixedStandings>
                  ) : faseAtual ? (
                    <StandingsPorGrupo key={faseAtual} standings={standings.data.filter((s) => s.phase === faseAtual)} />
                  ) : league.mixed_projection ? (
                    <MixedStandings key={slug} slug={slug}>
                      {standings.data.some((s) => s.group) ? <StandingsPorGrupo standings={standings.data} /> : <StandingsTable standings={standings.data} />}
                    </MixedStandings>
                  ) : league.competition_format === "liga" && !standings.data.some((s) => s.group) ? (
                    <LeagueStandings key={slug} slug={slug} standings={standings.data} />
                  ) : (
                    <StandingsPorGrupo standings={standings.data} />
                  )}
                </>
              ))}

            {abaAtual === "chave" && chave?.data && (
              <>
                <Atualizacao fetchedAt={chave.fetched_at} stale={chave.stale} />
                {chave.data.rule_note && <p className="mb-4 border-l-2 border-stone-300 pl-3 text-xs leading-relaxed text-stone-500"><strong className="text-stone-700">Como os confrontos são decididos.</strong> {chave.data.rule_note}</p>}
                <KnockoutBracket bracket={{ ...chave.data, trees: arvoresChave }} jogos={jogos} />
              </>
            )}

            {abaAtual === "playoffs" && (
              <>
                {chave && <Atualizacao fetchedAt={chave.fetched_at} stale={chave.stale} />}
                {partidasPlayoffs.length > 0 ? (
                  <>
                    <Playoffs partidas={partidasPlayoffs} />
                    {playoffsDeOutraDivisao.length > 0 && chave?.data && (
                      // Ex.: o playoff de acesso à divisão acima, cujos jogos pertencem ao torneio de cima (não estão nas partidas desta liga).
                      <div className="mt-8">
                        <KnockoutBracket bracket={{ ...chave.data, trees: playoffsDeOutraDivisao }} jogos={jogos} />
                      </div>
                    )}
                  </>
                ) : (
                  chave?.data && (
                    <>
                      {chave.data.rule_note && <p className="mb-4 border-l-2 border-stone-300 pl-3 text-xs leading-relaxed text-stone-500"><strong className="text-stone-700">Como os confrontos são decididos.</strong> {chave.data.rule_note}</p>}
                      <KnockoutBracket bracket={{ ...chave.data, trees: arvoresPlayoffs }} jogos={jogos} />
                    </>
                  )
                )}
              </>
            )}

            {abaAtual === "partidas" &&
              (carregandoFixtures ? (
                <LoadingState />
              ) : erroFixtures ? (
                <p role="alert" className="border border-stone-200 p-4 text-sm text-stone-500">Não foi possível carregar as partidas. Tente novamente em instantes.</p>
              ) : !fixtures || fixtures.data.length === 0 ? (
                <EmptyState title="Sem partidas para esta temporada" />
              ) : (
                <>
                  <Atualizacao fetchedAt={fixtures.fetched_at} stale={fixtures.stale} />
                  <MatchesByRound key={slug} matches={fixtures.data} />
                </>
              ))}

            {abaAtual === "artilheiros" &&
              (carregandoScorers ? (
                <LoadingState />
              ) : erroScorers ? (
                <p role="alert" className="border border-stone-200 p-4 text-sm text-stone-500">Não foi possível carregar os artilheiros. Tente novamente em instantes.</p>
              ) : (
                <>
                  {scorers && <Atualizacao fetchedAt={scorers.fetched_at} stale={scorers.stale} />}
                  <ScorersTable scorers={scorers?.data ?? []} />
                </>
              ))}
          </div>
        )}
      </div>
    </div>
  );
}
