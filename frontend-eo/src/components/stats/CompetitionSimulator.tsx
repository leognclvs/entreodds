import { Lock, RotateCcw } from "lucide-react";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { aggregateStandingsFromMatches } from "@/lib/standings";
import type { MatchListItem } from "@/types/catalog";

interface SimScore {
  home: number;
  away: number;
}

/**
 * Aba "Simulador": preenche placares hipotéticos das partidas futuras e vê
 * a classificação projetada em tempo real — réplica da aba `simulator` de
 * `CompetitionPage.tsx` do original. Cálculo 100% no cliente
 * (`aggregateStandingsFromMatches`, ver `lib/standings.ts`): a cada
 * caractere digitado recomputar via ida ao servidor seria lento demais pra
 * uma ferramenta interativa.
 */
export function CompetitionSimulator({ matches, matchdays }: { matches: MatchListItem[]; matchdays: number[] }) {
  const [simScores, setSimScores] = useState<Map<string, SimScore>>(new Map());

  const effectiveMatches = useMemo(
    () =>
      matches.map((m) => {
        if (m.status === "finished") return m;
        const sim = simScores.get(m.id);
        if (!sim) return m;
        return { ...m, home_score: sim.home, away_score: sim.away, status: "finished" as const };
      }),
    [matches, simScores],
  );

  const projectedStandings = useMemo(() => aggregateStandingsFromMatches(effectiveMatches), [effectiveMatches]);
  const realStandings = useMemo(() => aggregateStandingsFromMatches(matches), [matches]);

  function updateSim(matchId: string, side: "home" | "away", val: string) {
    const n = Math.max(0, Math.min(99, parseInt(val) || 0));
    setSimScores((prev) => {
      const next = new Map(prev);
      const existing = next.get(matchId) ?? { home: 0, away: 0 };
      next.set(matchId, { ...existing, [side]: n });
      return next;
    });
  }

  const simCount = simScores.size;
  const pendingCount = matches.filter((m) => m.status !== "finished").length;

  return (
    <div>
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3 border-b border-stone-200 pb-4">
        <div className="text-sm text-stone-500">
          {simCount > 0 ? (
            <span>
              {simCount} de {pendingCount} partidas simuladas
            </span>
          ) : (
            <span className="text-stone-400">Preencha os placares das partidas futuras para ver a classificação projetada.</span>
          )}
        </div>
        <button
          onClick={() => setSimScores(new Map())}
          disabled={simCount === 0}
          className="inline-flex items-center gap-1.5 border border-stone-300 px-3 py-1.5 text-xs font-semibold text-stone-600 hover:bg-red-50 hover:text-red-600 disabled:opacity-40"
        >
          <RotateCcw size={12} /> Resetar
        </button>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
        <div className="space-y-1 lg:col-span-3">
          {matchdays.map((md) => {
            const partidasDaRodada = matches.filter((m) => m.matchday === md);
            return (
              <div key={md}>
                <p className="px-2 py-1.5 text-[10px] font-semibold tracking-wider text-stone-400 uppercase">Rodada {md}</p>
                {partidasDaRodada.map((m) => {
                  const sim = simScores.get(m.id);
                  const finalizada = m.status === "finished";
                  return (
                    <div
                      key={m.id}
                      className={`flex items-center gap-2 border-b border-stone-100 px-3 py-2 ${finalizada ? "opacity-60" : "hover:bg-stone-50"}`}
                    >
                      <div className="flex-1 truncate text-right text-xs font-semibold text-stone-800">{m.home_team_name}</div>
                      <div className="flex shrink-0 items-center gap-1">
                        {finalizada ? (
                          <div className="flex items-center gap-1">
                            <Lock size={9} className="text-stone-400" />
                            <span className="font-mono text-sm font-bold text-stone-700">
                              {m.home_score}–{m.away_score}
                            </span>
                          </div>
                        ) : (
                          <>
                            <input
                              type="number"
                              min={0}
                              max={99}
                              value={sim?.home ?? ""}
                              placeholder="0"
                              onChange={(event) => updateSim(m.id, "home", event.target.value)}
                              className="w-9 border border-stone-300 py-0.5 text-center font-mono text-sm focus:border-stone-600 focus:outline-none"
                            />
                            <span className="text-sm font-bold text-stone-400">–</span>
                            <input
                              type="number"
                              min={0}
                              max={99}
                              value={sim?.away ?? ""}
                              placeholder="0"
                              onChange={(event) => updateSim(m.id, "away", event.target.value)}
                              className="w-9 border border-stone-300 py-0.5 text-center font-mono text-sm focus:border-stone-600 focus:outline-none"
                            />
                          </>
                        )}
                      </div>
                      <div className="flex-1 truncate text-xs font-semibold text-stone-800">{m.away_team_name}</div>
                    </div>
                  );
                })}
              </div>
            );
          })}
        </div>

        <div className="lg:col-span-2">
          <div className="sticky top-4">
            <p className="mb-3 text-xs font-bold tracking-wider text-stone-900 uppercase">
              Classificação Projetada
              {simCount > 0 && (
                <span className="ml-2 border border-amber-200 bg-amber-50 px-1.5 py-0.5 text-[9px] font-semibold text-amber-600">SIMULADO</span>
              )}
            </p>
            {projectedStandings.length === 0 ? (
              <p className="text-xs text-stone-400">Nenhuma partida finalizada ou simulada ainda.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="border-b border-stone-200 text-[9px] font-bold tracking-wider text-stone-400 uppercase">
                      <th className="px-1 py-2 text-left">#</th>
                      <th className="px-1 py-2 text-left">Time</th>
                      <th className="px-1 py-2 text-center">J</th>
                      <th className="px-1 py-2 text-center">SG</th>
                      <th className="px-1 py-2 text-center font-bold">Pts</th>
                    </tr>
                  </thead>
                  <tbody>
                    {projectedStandings.map((t, i) => {
                      const real = realStandings.find((s) => s.team === t.team);
                      const posDiff = real ? realStandings.indexOf(real) - i : 0;
                      return (
                        <tr key={t.team} className="border-b border-stone-50">
                          <td className="px-1 py-1.5 font-semibold text-stone-400">{i + 1}</td>
                          <td className="max-w-[110px] truncate px-1 py-1.5 font-semibold text-stone-800">
                            {t.teamId ? (
                              <Link to={`/times/${t.teamId}`} className="hover:underline">
                                {t.team}
                              </Link>
                            ) : (
                              t.team
                            )}
                          </td>
                          <td className="px-1 py-1.5 text-center font-mono text-stone-500">{t.played}</td>
                          <td
                            className={`px-1 py-1.5 text-center font-mono font-semibold ${
                              t.goalDiff > 0 ? "text-emerald-700" : t.goalDiff < 0 ? "text-red-600" : "text-stone-500"
                            }`}
                          >
                            {t.goalDiff > 0 ? "+" : ""}
                            {t.goalDiff}
                          </td>
                          <td className="px-1 py-1.5 text-center font-mono font-bold text-stone-900">
                            {t.points}
                            {posDiff !== 0 && simCount > 0 && (
                              <span className={`ml-1 text-[8px] ${posDiff > 0 ? "text-emerald-600" : "text-red-500"}`}>
                                {posDiff > 0 ? `↑${posDiff}` : `↓${Math.abs(posDiff)}`}
                              </span>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
