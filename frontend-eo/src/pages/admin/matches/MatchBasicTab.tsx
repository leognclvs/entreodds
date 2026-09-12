import { useAdminCompetitions, useAdminSeasons, useAdminTeams } from "@/hooks/useAdminCatalog";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";
import type { MatchFormInput, MatchStatus } from "@/types/catalogAdmin";

const STATUSES: { id: MatchStatus; label: string }[] = [
  { id: "scheduled", label: "Agendada" },
  { id: "live", label: "Ao vivo" },
  { id: "finished", label: "Encerrada" },
];

interface Props {
  form: MatchFormInput;
  atualizarCampo: <K extends keyof MatchFormInput>(campo: K, valor: MatchFormInput[K]) => void;
}

/** Aba "Básico": vínculos com o catálogo (competição/temporada/times), placar, data/status, formações, informações da partida (árbitro/estádio/técnicos), odds 1X2 rápidas e o ID Sofascore (upsert do scraper). */
export function MatchBasicTab({ form, atualizarCampo }: Props) {
  const { data: competicoes } = useAdminCompetitions();
  const { data: temporadas } = useAdminSeasons();
  const { data: times } = useAdminTeams();

  const temporadasDaCompeticao = (temporadas ?? []).filter((s) => !form.competition || s.competition === form.competition);

  function aoSelecionarTime(lado: "home" | "away", teamId: string) {
    const time = (times ?? []).find((t) => t.id === teamId);
    atualizarCampo(lado === "home" ? "home_team" : "away_team", teamId || null);
    atualizarCampo(lado === "home" ? "home_team_name" : "away_team_name", time?.name ?? "");
  }

  return (
    <div className="space-y-5">
      <div className="grid gap-5 sm:grid-cols-2">
        <div>
          <label className={classeLabel}>Competição</label>
          <select
            className={classeInput}
            value={form.competition ?? ""}
            onChange={(e) => atualizarCampo("competition", e.target.value || null)}
          >
            <option value="">— Nenhuma —</option>
            {(competicoes ?? []).map((c) => (
              <option key={c.id} value={c.id}>{c.name}</option>
            ))}
          </select>
        </div>
        <div>
          <label className={classeLabel}>Temporada</label>
          <select className={classeInput} value={form.season ?? ""} onChange={(e) => atualizarCampo("season", e.target.value || null)}>
            <option value="">— Nenhuma —</option>
            {temporadasDaCompeticao.map((s) => (
              <option key={s.id} value={s.id}>{s.name}</option>
            ))}
          </select>
        </div>
      </div>

      <div className="grid gap-5 sm:grid-cols-2">
        <div className="border border-stone-200 p-3">
          <p className="mb-3 text-[11px] font-bold tracking-wide text-stone-500 uppercase">Time da casa</p>
          <label className={classeLabel}>Selecionar do catálogo</label>
          <select className={`${classeInput} mb-3`} value={form.home_team ?? ""} onChange={(e) => aoSelecionarTime("home", e.target.value)}>
            <option value="">— Preencher manualmente —</option>
            {(times ?? []).map((t) => (
              <option key={t.id} value={t.id}>{t.name}</option>
            ))}
          </select>
          <label className={classeLabel}>Nome exibido</label>
          <input required className={classeInput} value={form.home_team_name} onChange={(e) => atualizarCampo("home_team_name", e.target.value)} />
        </div>
        <div className="border border-stone-200 p-3">
          <p className="mb-3 text-[11px] font-bold tracking-wide text-stone-500 uppercase">Time visitante</p>
          <label className={classeLabel}>Selecionar do catálogo</label>
          <select className={`${classeInput} mb-3`} value={form.away_team ?? ""} onChange={(e) => aoSelecionarTime("away", e.target.value)}>
            <option value="">— Preencher manualmente —</option>
            {(times ?? []).map((t) => (
              <option key={t.id} value={t.id}>{t.name}</option>
            ))}
          </select>
          <label className={classeLabel}>Nome exibido</label>
          <input required className={classeInput} value={form.away_team_name} onChange={(e) => atualizarCampo("away_team_name", e.target.value)} />
        </div>
      </div>

      <div className="grid grid-cols-2 gap-5 sm:grid-cols-4">
        <div>
          <label className={classeLabel}>Placar casa</label>
          <input type="number" className={classeInput} value={form.home_score} onChange={(e) => atualizarCampo("home_score", Number(e.target.value))} />
        </div>
        <div>
          <label className={classeLabel}>Placar visitante</label>
          <input type="number" className={classeInput} value={form.away_score} onChange={(e) => atualizarCampo("away_score", Number(e.target.value))} />
        </div>
        <div>
          <label className={classeLabel}>Pênaltis (casa)</label>
          <input
            type="number"
            className={classeInput}
            value={form.home_penalties ?? ""}
            onChange={(e) => atualizarCampo("home_penalties", e.target.value === "" ? null : Number(e.target.value))}
          />
        </div>
        <div>
          <label className={classeLabel}>Pênaltis (visitante)</label>
          <input
            type="number"
            className={classeInput}
            value={form.away_penalties ?? ""}
            onChange={(e) => atualizarCampo("away_penalties", e.target.value === "" ? null : Number(e.target.value))}
          />
        </div>
      </div>

      <div className="grid gap-5 sm:grid-cols-3">
        <div>
          <label className={classeLabel}>Data e hora</label>
          <input type="datetime-local" required className={classeInput} value={form.date} onChange={(e) => atualizarCampo("date", e.target.value)} />
        </div>
        <div>
          <label className={classeLabel}>Rodada</label>
          <input type="number" min={1} className={classeInput} value={form.matchday} onChange={(e) => atualizarCampo("matchday", Number(e.target.value))} />
        </div>
        <div>
          <label className={classeLabel}>Status</label>
          <select className={classeInput} value={form.status} onChange={(e) => atualizarCampo("status", e.target.value as MatchStatus)}>
            {STATUSES.map((s) => (
              <option key={s.id} value={s.id}>{s.label}</option>
            ))}
          </select>
        </div>
      </div>

      <div className="grid gap-5 sm:grid-cols-3">
        <div>
          <label className={classeLabel}>Grupo (fase de grupos)</label>
          <input className={classeInput} value={form.group_name} onChange={(e) => atualizarCampo("group_name", e.target.value)} />
        </div>
        <div>
          <label className={classeLabel}>Formação — casa</label>
          <input placeholder="4-3-3" className={classeInput} value={form.home_formation} onChange={(e) => atualizarCampo("home_formation", e.target.value)} />
        </div>
        <div>
          <label className={classeLabel}>Formação — visitante</label>
          <input placeholder="4-3-3" className={classeInput} value={form.away_formation} onChange={(e) => atualizarCampo("away_formation", e.target.value)} />
        </div>
      </div>

      <div className="grid gap-5 sm:grid-cols-2">
        <div>
          <label className={classeLabel}>Árbitro</label>
          <input className={classeInput} value={form.referee_name} onChange={(e) => atualizarCampo("referee_name", e.target.value)} />
        </div>
        <div>
          <label className={classeLabel}>Estádio / Cidade</label>
          <div className="flex gap-2">
            <input className={classeInput} value={form.venue_name} onChange={(e) => atualizarCampo("venue_name", e.target.value)} />
            <input className={classeInput} value={form.venue_city} onChange={(e) => atualizarCampo("venue_city", e.target.value)} />
          </div>
        </div>
        <div>
          <label className={classeLabel}>Técnico — casa</label>
          <input className={classeInput} value={form.home_coach} onChange={(e) => atualizarCampo("home_coach", e.target.value)} />
        </div>
        <div>
          <label className={classeLabel}>Técnico — visitante</label>
          <input className={classeInput} value={form.away_coach} onChange={(e) => atualizarCampo("away_coach", e.target.value)} />
        </div>
      </div>

      <div className="border border-stone-200 p-3">
        <p className="mb-3 text-[11px] font-bold tracking-wide text-stone-500 uppercase">Odds 1X2 (atalho — histórico completo fica em Odds &gt; Oportunidades)</p>
        <div className="grid grid-cols-3 gap-4">
          {(["odds_home", "odds_draw", "odds_away"] as const).map((campo) => (
            <div key={campo}>
              <label className={classeLabel}>{campo === "odds_home" ? "1" : campo === "odds_draw" ? "X" : "2"}</label>
              <input
                type="number"
                step="0.01"
                className={classeInput}
                value={form[campo] ?? ""}
                onChange={(e) => atualizarCampo(campo, e.target.value === "" ? null : Number(e.target.value))}
              />
            </div>
          ))}
        </div>
      </div>

      <div>
        <label className={classeLabel}>ID Sofascore (usado pelo scraper para upsert sem duplicar)</label>
        <input
          type="number"
          className={classeInput}
          value={form.sofascore_id ?? ""}
          onChange={(e) => atualizarCampo("sofascore_id", e.target.value === "" ? null : Number(e.target.value))}
        />
      </div>
    </div>
  );
}
