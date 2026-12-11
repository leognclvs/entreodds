import { ChevronLeft, ChevronRight } from "lucide-react";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { TeamLogo } from "@/components/ui/TeamLogo";
import { useTeamLogoMap } from "@/hooks/useCatalog";
import { formatDataBR, formatHoraBR } from "@/lib/format";
import type { MatchListItem } from "@/types/catalog";

const STATUS_LABEL: Record<MatchListItem["status"], string> = {
  scheduled: "Agendada",
  live: "Ao vivo",
  finished: "Encerrada",
};

/** Aba "Partidas": navegação por rodada (matchday), réplica do padrão do site original — em vez de uma lista corrida de todas as partidas da temporada de uma vez. */
export function MatchesByRound({ matches }: { matches: MatchListItem[] }) {
  const rodadas = useMemo(() => Array.from(new Set(matches.map((m) => m.matchday))).sort((a, b) => a - b), [matches]);

  const rodadaPadrao = useMemo(() => {
    // 1. rodada com jogo AO VIVO agora
    const aoVivo = matches.find((m) => m.status === "live");
    if (aoVivo) return aoVivo.matchday;
    // 2. rodada do próximo jogo agendado (o mais cedo no futuro)
    const agora = Date.now();
    const futuros = matches
      .filter((m) => m.status !== "finished" && new Date(m.date).getTime() >= agora)
      .sort((a, b) => a.date.localeCompare(b.date));
    if (futuros.length > 0) return futuros[0].matchday;
    // 3. temporada encerrada → última rodada
    return rodadas[rodadas.length - 1] ?? 1;
  }, [matches, rodadas]);

  const [rodada, setRodada] = useState<number | null>(null);
  const rodadaAtual = rodada !== null && rodadas.includes(rodada) ? rodada : rodadaPadrao;
  const indice = rodadas.indexOf(rodadaAtual);
  const logos = useTeamLogoMap();

  const partidasDaRodada = matches
    .filter((m) => m.matchday === rodadaAtual)
    .sort((a, b) => (a.tie_start ?? a.date).localeCompare(b.tie_start ?? b.date) || a.date.localeCompare(b.date));

  const rotulo = partidasDaRodada[0]?.round_label ?? `Rodada ${rodadaAtual}`;

  if (rodadas.length === 0) return <p className="py-8 text-center text-stone-400">Nenhuma partida cadastrada.</p>;

  return (
    <div>
      <div className="mb-6 flex items-center justify-center gap-3">
        <button
          aria-label="Rodada anterior"
          onClick={() => setRodada(rodadas[Math.max(0, indice - 1)])}
          disabled={indice <= 0}
          className="text-stone-400 hover:text-stone-900 disabled:opacity-30"
        >
          <ChevronLeft className="h-5 w-5" />
        </button>
        <span className="text-sm font-semibold tracking-wider text-stone-700 uppercase">{rotulo}</span>
        <button
          aria-label="Próxima rodada"
          onClick={() => setRodada(rodadas[Math.min(rodadas.length - 1, indice + 1)])}
          disabled={indice >= rodadas.length - 1}
          className="text-stone-400 hover:text-stone-900 disabled:opacity-30"
        >
          <ChevronRight className="h-5 w-5" />
        </button>
      </div>

      <div className="space-y-2">
        {partidasDaRodada.map((m) => (
          <Link
            key={m.id}
            to={`/partidas/${m.id}`}
            className="flex items-center justify-between border border-stone-200 px-4 py-3 transition-colors hover:border-stone-900 hover:bg-stone-50"
          >
            <span className="flex flex-1 items-center justify-end gap-2 text-right text-sm font-semibold text-stone-800">
              {m.home_team_name}
              <TeamLogo name={m.home_team_name} logoUrl={m.home_team_logo ?? logos.get(m.home_team_name)} size={22} />
            </span>
            <span className="mx-4 flex flex-col items-center">
              {m.status === "finished" || m.status === "live" || m.walkover ? (
                <span className={`font-mono text-lg font-bold ${m.status === "live" ? "text-red-600" : "text-stone-900"}`}>
                  {m.walkover ? `${m.walkover.home_score} - ${m.walkover.away_score}` : `${m.home_score} - ${m.away_score}`}
                </span>
              ) : (
                <span className="text-xs text-stone-400">{formatDataBR(m.date)}</span>
              )}
              <span title={m.walkover?.reason ?? (m.status === "scheduled" ? "Horário de Brasília" : undefined)} className={`inline-flex items-center gap-1 text-[10px] tracking-wider uppercase ${m.status === "live" ? "live-clock-pulse font-semibold text-red-600" : "text-stone-400"}`}>{m.status === "live" && <span aria-hidden="true" className="h-1 w-1 rounded-full bg-red-500" />}{m.leg ? `${m.leg} · ` : ""}{m.walkover ? m.walkover.label : m.status === "scheduled" ? (m.postponed ? "Adiada" : m.kickoff_tbc ? "A confirmar" : formatHoraBR(m.date)) : m.status === "live" ? m.live_time ?? "Ao vivo" : STATUS_LABEL[m.status]}</span>
            </span>
            <span className="flex flex-1 items-center gap-2 text-sm font-semibold text-stone-800">
              <TeamLogo name={m.away_team_name} logoUrl={m.away_team_logo ?? logos.get(m.away_team_name)} size={22} />
              {m.away_team_name}
            </span>
          </Link>
        ))}
      </div>
    </div>
  );
}
