import { clsx } from "clsx";
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useAdminMatch, useCreateMatch, useUpdateMatch } from "@/hooks/useAdminMatches";
import { MatchBasicTab } from "@/pages/admin/matches/MatchBasicTab";
import { MatchEventsTab } from "@/pages/admin/matches/MatchEventsTab";
import { MatchLineupTab } from "@/pages/admin/matches/MatchLineupTab";
import { MatchStatsTab } from "@/pages/admin/matches/MatchStatsTab";
import { MATCH_STAT_FIELDS } from "@/types/catalogAdmin";
import type { MatchAdminFull, MatchFormInput } from "@/types/catalogAdmin";

type Aba = "basico" | "estatisticas" | "eventos" | "escalacao";

const ABAS: { id: Aba; label: string }[] = [
  { id: "basico", label: "Básico" },
  { id: "estatisticas", label: "Estatísticas" },
  { id: "eventos", label: "Eventos" },
  { id: "escalacao", label: "Escalação" },
];

/** ISO da API → valor aceito por `<input type="datetime-local">`. */
function paraDatetimeLocal(iso: string): string {
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function valorInicial(): MatchFormInput {
  return {
    competition: null,
    season: null,
    group_name: "",
    home_team: null,
    away_team: null,
    home_team_name: "",
    away_team_name: "",
    home_score: 0,
    away_score: 0,
    home_penalties: null,
    away_penalties: null,
    date: paraDatetimeLocal(new Date().toISOString()),
    matchday: 1,
    status: "scheduled",
    home_formation: "",
    away_formation: "",
    referee_name: "",
    venue_name: "",
    venue_city: "",
    home_coach: "",
    away_coach: "",
    odds_home: null,
    odds_draw: null,
    odds_away: null,
    sofascore_id: null,
    stats: {},
  };
}

function paraFormInput(m: MatchAdminFull): MatchFormInput {
  const stats: MatchFormInput["stats"] = {};
  for (const campo of MATCH_STAT_FIELDS) {
    stats[campo.key] = {
      home: Number((m as unknown as Record<string, unknown>)[`home_${campo.key}`] ?? 0),
      away: Number((m as unknown as Record<string, unknown>)[`away_${campo.key}`] ?? 0),
    };
  }
  return {
    competition: m.competition,
    season: m.season,
    group_name: m.group_name ?? "",
    home_team: m.home_team,
    away_team: m.away_team,
    home_team_name: m.home_team_name,
    away_team_name: m.away_team_name,
    home_score: m.home_score,
    away_score: m.away_score,
    home_penalties: m.home_penalties,
    away_penalties: m.away_penalties,
    date: paraDatetimeLocal(m.date),
    matchday: m.matchday,
    status: m.status,
    home_formation: m.home_formation ?? "",
    away_formation: m.away_formation ?? "",
    referee_name: m.referee_name ?? "",
    venue_name: m.venue_name ?? "",
    venue_city: m.venue_city ?? "",
    home_coach: m.home_coach ?? "",
    away_coach: m.away_coach ?? "",
    odds_home: m.odds_home != null ? Number(m.odds_home) : null,
    odds_draw: m.odds_draw != null ? Number(m.odds_draw) : null,
    odds_away: m.odds_away != null ? Number(m.odds_away) : null,
    sofascore_id: m.sofascore_id,
    stats,
  };
}

/** Editor de partida — Básico/Estatísticas/Eventos/Escalação. As duas últimas abas exigem a partida já salva (precisam de um `matchId` real pra vincular eventos/jogadores), então ficam desabilitadas na criação até o primeiro "Salvar". */
export default function AdminMatchForm() {
  const { id: idParam } = useParams<{ id: string }>();
  const editando = Boolean(idParam);
  const navigate = useNavigate();

  const { data: existente, isLoading: carregandoExistente } = useAdminMatch(idParam);
  const criar = useCreateMatch();
  const atualizar = useUpdateMatch();

  const [matchId, setMatchId] = useState<string | undefined>(idParam);
  const [aba, setAba] = useState<Aba>("basico");
  const [form, setForm] = useState<MatchFormInput>(valorInicial);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    if (existente) setForm(paraFormInput(existente));
  }, [existente]);

  function atualizarCampo<K extends keyof MatchFormInput>(campo: K, valor: MatchFormInput[K]) {
    setForm((f) => ({ ...f, [campo]: valor }));
  }

  async function aoSubmeter(e: React.FormEvent) {
    e.preventDefault();
    setErro(null);
    const payload: MatchFormInput = { ...form, date: new Date(form.date).toISOString() };

    try {
      if (matchId) {
        await atualizar.mutateAsync({ id: matchId, input: payload });
      } else {
        const criada = await criar.mutateAsync(payload);
        setMatchId(criada.id);
        navigate(`/admin/coleta/${criada.id}`, { replace: true });
      }
    } catch (err) {
      const detalhe = (err as { response?: { data?: Record<string, unknown> } })?.response?.data;
      setErro(detalhe ? JSON.stringify(detalhe) : "Não foi possível salvar a partida.");
    }
  }

  if (editando && carregandoExistente) return <LoadingState />;
  if (editando && !carregandoExistente && !existente) return <EmptyState title="Partida não encontrada" />;

  const salvando = criar.isPending || atualizar.isPending;

  return (
    <div className="mx-auto max-w-3xl">
      <div className="mb-6 flex items-center justify-between">
        <div>
          <h2 className="font-serif text-2xl font-bold text-stone-900">
            {matchId ? "Editar Partida" : "Nova Partida"}
          </h2>
          <p className="text-sm text-stone-500">
            {form.home_team_name && form.away_team_name ? `${form.home_team_name} vs ${form.away_team_name}` : "Preencha os dados básicos e salve."}
          </p>
        </div>
        <Link to="/admin/coleta" className="text-sm font-semibold text-stone-500 hover:text-stone-900">
          ← Voltar
        </Link>
      </div>

      <div className="mb-6 flex gap-1 border-b border-stone-200">
        {ABAS.map((item) => {
          const desabilitada = !matchId && item.id !== "basico";
          return (
            <button
              key={item.id}
              type="button"
              disabled={desabilitada}
              onClick={() => setAba(item.id)}
              title={desabilitada ? "Salve a partida primeiro" : undefined}
              className={clsx(
                "px-3 py-2 text-xs font-semibold uppercase",
                desabilitada
                  ? "cursor-not-allowed text-stone-300"
                  : aba === item.id
                    ? "border-b-2 border-stone-900 text-stone-900"
                    : "text-stone-400 hover:text-stone-700",
              )}
            >
              {item.label}
            </button>
          );
        })}
      </div>

      {aba === "basico" && (
        <form onSubmit={aoSubmeter}>
          <MatchBasicTab form={form} atualizarCampo={atualizarCampo} />

          {erro && <p className="mt-4 border border-red-300 bg-red-50 p-3 text-xs text-red-700">{erro}</p>}

          <div className="mt-5 flex items-center gap-3 border-t border-stone-200 pt-5">
            <button
              type="submit"
              disabled={salvando}
              className="bg-stone-900 px-5 py-2.5 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50"
            >
              {salvando ? "Salvando..." : matchId ? "Salvar alterações" : "Criar partida"}
            </button>
            <Link to="/admin/coleta" className="text-sm font-semibold text-stone-500 hover:text-stone-900">
              Cancelar
            </Link>
          </div>
        </form>
      )}

      {aba === "estatisticas" && (
        <form onSubmit={aoSubmeter}>
          <MatchStatsTab form={form} atualizarCampo={atualizarCampo} />
          {erro && <p className="mt-4 border border-red-300 bg-red-50 p-3 text-xs text-red-700">{erro}</p>}
          <div className="mt-5 border-t border-stone-200 pt-5">
            <button
              type="submit"
              disabled={salvando}
              className="bg-stone-900 px-5 py-2.5 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50"
            >
              {salvando ? "Salvando..." : "Salvar estatísticas"}
            </button>
          </div>
        </form>
      )}

      {aba === "eventos" && matchId && (
        <MatchEventsTab matchId={matchId} homeTeamName={form.home_team_name} awayTeamName={form.away_team_name} />
      )}

      {aba === "escalacao" && matchId && (
        <MatchLineupTab
          matchId={matchId}
          homeTeamName={form.home_team_name}
          awayTeamName={form.away_team_name}
          homeTeamId={form.home_team}
          awayTeamId={form.away_team}
        />
      )}
    </div>
  );
}
