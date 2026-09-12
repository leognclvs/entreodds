import { useState } from "react";

import { RadarChart } from "@/components/charts/RadarChart";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useAnalyticsFilterOptions, useCompareCoach, useComparePlayer, useCompareTeam } from "@/hooks/useAnalytics";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";
import type { EntityProfile, PlayerProfile } from "@/types/analytics";

type Modo = "time" | "tecnico" | "jogador";

function EntityProfileCard({ profile }: { profile: EntityProfile }) {
  return (
    <div className="border border-stone-200 bg-paper p-4">
      <h4 className="mb-3 font-serif text-base font-bold text-stone-900">{profile.label}</h4>
      {profile.matches_played === 0 ? (
        <p className="text-xs text-stone-400">Sem partidas no filtro atual.</p>
      ) : (
        <dl className="grid grid-cols-2 gap-y-1.5 text-sm">
          <dt className="text-stone-400">Jogos</dt><dd className="text-right font-mono">{profile.matches_played}</dd>
          <dt className="text-stone-400">V-E-D</dt><dd className="text-right font-mono">{profile.wins}-{profile.draws}-{profile.losses}</dd>
          <dt className="text-stone-400">Gols pró/contra</dt><dd className="text-right font-mono">{profile.goals_for}/{profile.goals_against}</dd>
          <dt className="text-stone-400">Média gols pró</dt><dd className="text-right font-mono">{profile.avg_goals_for.toFixed(2)}</dd>
          <dt className="text-stone-400">Posse média</dt><dd className="text-right font-mono">{profile.avg_possession?.toFixed(1) ?? "—"}%</dd>
          <dt className="text-stone-400">xG médio</dt><dd className="text-right font-mono">{profile.avg_xg?.toFixed(2) ?? "—"}</dd>
          <dt className="text-stone-400">Ambos marcam</dt><dd className="text-right font-mono">{profile.btts_percent.toFixed(1)}%</dd>
          <dt className="text-stone-400">Clean sheet</dt><dd className="text-right font-mono">{profile.clean_sheet_percent.toFixed(1)}%</dd>
        </dl>
      )}
    </div>
  );
}

function PlayerProfileCard({ profile }: { profile: PlayerProfile }) {
  return (
    <div className="border border-stone-200 bg-paper p-4">
      <h4 className="mb-3 font-serif text-base font-bold text-stone-900">{profile.label}</h4>
      {profile.matches_played === 0 ? (
        <p className="text-xs text-stone-400">Sem partidas registradas.</p>
      ) : (
        <dl className="grid grid-cols-2 gap-y-1.5 text-sm">
          <dt className="text-stone-400">Time atual</dt><dd className="text-right font-medium">{profile.team_name ?? "—"}</dd>
          <dt className="text-stone-400">Jogos</dt><dd className="text-right font-mono">{profile.matches_played}</dd>
          <dt className="text-stone-400">Gols/assist.</dt><dd className="text-right font-mono">{profile.goals}/{profile.assists}</dd>
          <dt className="text-stone-400">Nota média</dt><dd className="text-right font-mono">{profile.avg_rating?.toFixed(2) ?? "—"}</dd>
          <dt className="text-stone-400">xG médio</dt><dd className="text-right font-mono">{profile.avg_xg.toFixed(2)}</dd>
          <dt className="text-stone-400">xA médio</dt><dd className="text-right font-mono">{profile.avg_xa.toFixed(2)}</dd>
          <dt className="text-stone-400">Passes-chave</dt><dd className="text-right font-mono">{profile.avg_key_passes.toFixed(1)}</dd>
          <dt className="text-stone-400">Desarmes</dt><dd className="text-right font-mono">{profile.avg_tackles.toFixed(1)}</dd>
        </dl>
      )}
    </div>
  );
}

export function ComparatorTab() {
  const [modo, setModo] = useState<Modo>("time");
  const [a, setA] = useState("");
  const [b, setB] = useState("");
  const { data: options } = useAnalyticsFilterOptions();

  const compareTeam = useCompareTeam(modo === "time" ? a : "", modo === "time" ? b : "", {});
  const compareCoach = useCompareCoach(modo === "tecnico" ? a : "", modo === "tecnico" ? b : "", {});
  const comparePlayer = useComparePlayer(modo === "jogador" ? a : "", modo === "jogador" ? b : "");

  const resultado = modo === "time" ? compareTeam : modo === "tecnico" ? compareCoach : comparePlayer;

  return (
    <div>
      <div className="mb-4 flex flex-wrap items-end gap-3 border border-stone-200 bg-stone-50 p-3">
        <div>
          <label className={classeLabel}>Comparar</label>
          <select className={classeInput} value={modo} onChange={(e) => { setModo(e.target.value as Modo); setA(""); setB(""); }}>
            <option value="time">Times</option>
            <option value="tecnico">Técnicos</option>
            <option value="jogador">Jogadores</option>
          </select>
        </div>
        {modo === "time" && (
          <>
            <SeletorEntidade label="Time A" value={a} onChange={setA} options={options?.teams ?? []} />
            <SeletorEntidade label="Time B" value={b} onChange={setB} options={options?.teams ?? []} />
          </>
        )}
        {modo === "tecnico" && (
          <>
            <SeletorEntidade label="Técnico A" value={a} onChange={setA} options={options?.coaches ?? []} />
            <SeletorEntidade label="Técnico B" value={b} onChange={setB} options={options?.coaches ?? []} />
          </>
        )}
        {modo === "jogador" && (
          <>
            <div>
              <label className={classeLabel}>Jogador A</label>
              <input className={classeInput} value={a} onChange={(e) => setA(e.target.value)} placeholder="Nome exato do jogador" />
            </div>
            <div>
              <label className={classeLabel}>Jogador B</label>
              <input className={classeInput} value={b} onChange={(e) => setB(e.target.value)} placeholder="Nome exato do jogador" />
            </div>
          </>
        )}
      </div>

      {!a || !b ? (
        <EmptyState title="Selecione as duas entidades para comparar" />
      ) : resultado.isLoading ? (
        <LoadingState />
      ) : !resultado.data ? (
        <EmptyState title="Sem dados para essa comparação" />
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {modo === "jogador" ? (
            <>
              <PlayerProfileCard profile={resultado.data.a as PlayerProfile} />
              <PlayerProfileCard profile={resultado.data.b as PlayerProfile} />
            </>
          ) : (
            <>
              <EntityProfileCard profile={resultado.data.a as EntityProfile} />
              <EntityProfileCard profile={resultado.data.b as EntityProfile} />
            </>
          )}
          <div className="border border-stone-200 bg-paper p-4 lg:col-span-2">
            <h4 className="mb-2 text-xs font-bold tracking-wide text-stone-500 uppercase">Radar comparativo</h4>
            <RadarChart data={resultado.data.radar} labelA={a} labelB={b} />
          </div>
        </div>
      )}
    </div>
  );
}

function SeletorEntidade({ label, value, onChange, options }: { label: string; value: string; onChange: (v: string) => void; options: string[] }) {
  return (
    <div>
      <label className={classeLabel}>{label}</label>
      <select className={classeInput} value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">Selecione...</option>
        {options.map((o) => (
          <option key={o} value={o}>{o}</option>
        ))}
      </select>
    </div>
  );
}
