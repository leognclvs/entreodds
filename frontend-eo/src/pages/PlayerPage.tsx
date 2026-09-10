import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";

import { ColumnSelector } from "@/components/stats/ColumnSelector";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { DEFAULT_PLAYER_STAT_KEYS, PLAYER_STAT_CATALOG, PLAYER_STAT_CATEGORY_LABEL } from "@/config/playerStatCatalog";
import { useSmPlayer } from "@/hooks/useSportmonks";
import { formatShortDate } from "@/lib/format";
import type { PlayerCompetitionStats } from "@/types/catalog";

function corNota(nota: number): string {
  if (nota >= 8) return "text-emerald-700";
  if (nota >= 7) return "text-blue-700";
  if (nota >= 6) return "text-stone-700";
  return "text-red-600";
}

export default function PlayerPage() {
  const { playerId } = useParams<{ playerId: string }>();
  const { data: bundle, isLoading: carregandoJogador } = useSmPlayer(playerId);
  const player = bundle?.data.player;
  const stats = bundle?.data.stats;
  const carregandoStats = carregandoJogador;

  if (carregandoJogador) return <LoadingState />;
  if (!player) return <EmptyState title="Jogador não encontrado" />;

  const geral = stats?.geral;

  return (
    <div>
      <div className="mb-8 flex flex-col gap-4 border-b border-stone-200 pb-6 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-4">
          {player.photo ? (
            <img src={player.photo} alt={player.name} className="h-20 w-20 rounded-full object-cover" />
          ) : (
            <span className="flex h-20 w-20 items-center justify-center rounded-full bg-stone-200 font-serif text-2xl font-bold text-stone-500">
              {player.name.charAt(0).toUpperCase()}
            </span>
          )}
          <div>
            <h2 className="font-serif text-2xl font-bold text-stone-900 sm:text-3xl">{player.name}</h2>
            <p className="text-sm text-stone-500">
              {player.position}
              {player.number != null && ` · #${player.number}`}
              {player.nationality && ` · ${player.nationality}`}
              {player.age != null && ` · ${player.age} anos`}
            </p>
          </div>
        </div>

        {geral && geral.rating > 0 && (
          <div className="text-center">
            <p className={`font-mono text-4xl font-black ${corNota(geral.rating)}`}>{geral.rating.toFixed(1)}</p>
            <p className="text-xs tracking-wider text-stone-400 uppercase">{geral.matches_played} jogos</p>
          </div>
        )}
      </div>

      {carregandoStats ? (
        <LoadingState />
      ) : !geral || geral.matches_played === 0 ? (
        <EmptyState title="Sem estatísticas registradas ainda" description="Estatísticas de partida (Sofascore) ainda não foram cadastradas para este jogador." />
      ) : (
        <div className="space-y-10">
          <section>
            <h3 className="mb-4 font-serif text-lg font-bold text-stone-900">Resumo (toda a carreira registrada)</h3>
            <div className="grid grid-cols-3 gap-4 sm:grid-cols-6">
              {[
                ["Jogos", geral.matches_played], ["Minutos", geral.minutes_played],
                ["Gols", geral.goals], ["Assistências", geral.assists],
                ["xG", geral.xg.toFixed(2)], ["xA", geral.xa.toFixed(2)],
                ["Finalizações", geral.shots], ["No Alvo", geral.shots_on_target],
                ["Passes", geral.passes], ["Passe %", `${geral.pass_accuracy.toFixed(0)}%`],
                ["Passes-Chave", geral.key_passes], ["Dribles Certos", geral.dribbles_won],
                ["Grandes Chances", geral.big_chances], ["Duelos Vencidos", geral.duels_won],
                ["Desarmes", geral.tackles], ["Interceptações", geral.interceptions],
                ["Cortes", geral.clearances], ["Faltas Cometidas", geral.fouls_committed],
                ...(geral.saves > 0
                  ? [["Defesas", geral.saves], ["Gols Sofridos", geral.goals_conceded]]
                  : []),
                ["Amarelos", geral.yellow_cards], ["Vermelhos", geral.red_cards],
              ].map(([label, value]) => (
                <div key={label as string} className="border border-stone-200 py-3 text-center">
                  <p className="font-mono text-xl font-bold text-stone-900">{value}</p>
                  <p className="text-[10px] tracking-wider text-stone-400 uppercase">{label}</p>
                </div>
              ))}
            </div>
          </section>

          <section>
            <h3 className="mb-4 font-serif text-lg font-bold text-stone-900">Por Competição / Temporada</h3>
            <TabelaPorCompeticaoTemporada linhas={stats?.por_competicao ?? []} />
          </section>

          <section hidden={(stats?.partidas_recentes ?? []).length === 0}>
            <h3 className="mb-4 font-serif text-lg font-bold text-stone-900">Últimas Partidas</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
                    <th className="py-2 text-left">Data</th>
                    <th className="py-2 text-left">Partida</th>
                    <th className="w-14 py-2 text-center">Min</th>
                    <th className="w-12 py-2 text-center">G</th>
                    <th className="w-12 py-2 text-center">A</th>
                    <th className="w-14 py-2 text-center">Fin.</th>
                    <th className="w-14 py-2 text-center">xG</th>
                    <th className="w-14 py-2 text-center">Nota</th>
                  </tr>
                </thead>
                <tbody>
                  {(stats?.partidas_recentes ?? []).map((m) => (
                    <tr key={m.match_id} className="border-b border-stone-100 hover:bg-stone-50">
                      <td className="py-2 text-stone-500">{formatShortDate(m.date)}</td>
                      <td className="py-2 text-stone-700">
                        {m.home_team} {m.home_score}-{m.away_score} {m.away_team}
                      </td>
                      <td className="text-center text-stone-600">{m.minutes_played}</td>
                      <td className="text-center font-bold text-stone-900">{m.goals || "–"}</td>
                      <td className="text-center text-stone-600">{m.assists || "–"}</td>
                      <td className="text-center text-stone-600">{m.shots}</td>
                      <td className="text-center text-stone-600">{Number(m.xg).toFixed(2)}</td>
                      <td className={`text-center font-mono font-bold ${corNota(m.rating)}`}>
                        {m.rating > 0 ? Number(m.rating).toFixed(1) : "–"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      )}
    </div>
  );
}

const CHAVE_STORAGE_COLUNAS_JOGADOR = "eo:colunas-estatisticas-jogador";

function carregarColunasSalvas(): Set<string> {
  try {
    const bruto = localStorage.getItem(CHAVE_STORAGE_COLUNAS_JOGADOR);
    if (bruto) return new Set(JSON.parse(bruto) as string[]);
  } catch {
    // localStorage indisponível — cai para o padrão abaixo
  }
  return new Set(DEFAULT_PLAYER_STAT_KEYS);
}

/** Uma linha por par competição/temporada (não só competição — pedido explícito do usuário), com TODAS as estatísticas de `PlayerMatchStat` disponíveis via o botão "Colunas" (a tabela ficaria ilegível mostrando tudo de uma vez). */
function TabelaPorCompeticaoTemporada({ linhas }: { linhas: PlayerCompetitionStats[] }) {
  const [colunas, setColunas] = useState<Set<string>>(carregarColunasSalvas);

  useEffect(() => {
    try {
      localStorage.setItem(CHAVE_STORAGE_COLUNAS_JOGADOR, JSON.stringify([...colunas]));
    } catch {
      // conveniência apenas — falha silenciosa
    }
  }, [colunas]);

  if (linhas.length === 0) return <p className="text-sm text-stone-400">Sem dados por competição/temporada.</p>;

  const statsVisiveis = PLAYER_STAT_CATALOG.filter((s) => colunas.has(s.key));

  return (
    <div>
      <div className="mb-3 flex justify-end">
        <ColumnSelector
          selected={colunas}
          onChange={setColunas}
          catalog={PLAYER_STAT_CATALOG}
          categoryLabels={PLAYER_STAT_CATEGORY_LABEL}
        />
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
              <th className="sticky left-0 z-10 min-w-36 bg-paper py-2 pr-2 text-left after:absolute after:inset-y-0 after:-right-px after:w-px after:bg-stone-900 after:content-['']">
                Competição
              </th>
              <th className="w-12 py-2 text-center">J</th>
              {statsVisiveis.map((s) => (
                <th key={s.key} className="w-16 px-1 py-2 text-center">{s.label}</th>
              ))}
              <th className="w-14 py-2 text-center">Nota</th>
            </tr>
          </thead>
          <tbody>
            {linhas.map((l) => (
              <tr key={`${l.competition_name}-${l.season_name}`} className="group border-b border-stone-100 hover:bg-stone-50">
                <td className="sticky left-0 z-10 min-w-36 bg-paper py-2 pr-2 group-hover:bg-stone-50 after:absolute after:inset-y-0 after:-right-px after:w-px after:bg-stone-200 after:content-['']">
                  <span className="block font-semibold text-stone-900">{l.competition_name}</span>
                  <span className="block text-xs text-stone-400">{l.season_name}</span>
                </td>
                <td className="text-center text-stone-600">{l.matches_played}</td>
                {statsVisiveis.map((s) => {
                  const valor = Number((l as unknown as Record<string, number>)[s.key] ?? 0);
                  return (
                    <td key={s.key} className="px-1 py-2 text-center text-stone-600">
                      {valor.toFixed(s.decimals ?? 0)}
                      {s.suffix ?? ""}
                    </td>
                  );
                })}
                <td className={`text-center font-mono font-bold ${corNota(l.rating)}`}>{l.rating > 0 ? l.rating.toFixed(1) : "–"}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {statsVisiveis.length === 0 && <p className="py-6 text-center text-stone-400">Nenhuma coluna selecionada — use "Colunas".</p>}
      </div>
    </div>
  );
}
