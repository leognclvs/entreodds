import { Plus, Trash2 } from "lucide-react";
import { useMemo, useState } from "react";

import { AdminModal } from "@/components/admin/AdminModal";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import {
  useAdminCompetitionChampions,
  useAdminCompetitionRules,
  useAdminCompetitions,
  useAdminSeasons,
  useAdminStandingsAdjustments,
  useAdminTeams,
  useCreateCompetitionChampion,
  useCreateCompetitionRule,
  useCreateStandingsAdjustment,
  useDeleteCompetitionChampion,
  useDeleteCompetitionRule,
  useDeleteStandingsAdjustment,
  useUpdateCompetitionRule,
} from "@/hooks/useAdminCatalog";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";
import {
  COMPETITION_RULE_TYPES,
  TARGET_STAGE_SUGESTOES,
  type CompetitionChampionFormInput,
  type CompetitionRuleAdmin,
  type CompetitionRuleFormInput,
  type CompetitionRuleType,
  type StandingsAdjustmentFormInput,
} from "@/types/catalogAdmin";

function valorInicialRegra(competitionId: string): CompetitionRuleFormInput {
  return {
    competition: competitionId,
    season: null,
    position_from: 1,
    position_to: 1,
    rule_type: "classification",
    target_competition: null,
    target_stage: "",
    source_competition: null,
    description: "",
    color: "#10b981",
    sort_order: 0,
  };
}

function paraFormInputRegra(r: CompetitionRuleAdmin): CompetitionRuleFormInput {
  return {
    competition: r.competition,
    season: r.season,
    position_from: r.position_from,
    position_to: r.position_to,
    rule_type: r.rule_type,
    target_competition: r.target_competition,
    target_stage: r.target_stage,
    source_competition: r.source_competition,
    description: r.description,
    color: r.color,
    sort_order: r.sort_order,
  };
}

/**
 * "Regras" — antes só dava pra gerenciar `CompetitionRule`/
 * `CompetitionChampion`/`StandingsAdjustment` pelo Django Admin (ver
 * histórico de `AdminCatalog.tsx`); os três ViewSets já eram staff-write
 * completos, só faltava esta tela. Escopado a UMA competição por vez (as
 * regras não fazem sentido soltas, sempre pertencem a uma competição) —
 * por isso o seletor no topo, igual ao padrão já usado em
 * `AdminColetaAutomatica.tsx`.
 */
export function RegrasTab() {
  const { data: competicoes } = useAdminCompetitions();
  const [competitionId, setCompetitionId] = useState("");

  return (
    <div>
      <div className="mb-6 border border-stone-200 bg-stone-50 p-4">
        <label className={classeLabel}>Competição</label>
        <select className={classeInput} value={competitionId} onChange={(e) => setCompetitionId(e.target.value)}>
          <option value="">Selecione uma competição...</option>
          {(competicoes ?? []).map((c) => (
            <option key={c.id} value={c.id}>{c.name}</option>
          ))}
        </select>
      </div>

      {!competitionId ? (
        <EmptyState title="Selecione uma competição" description="Escolha acima para ver/editar zonas de classificação, campeões e ajustes de tabela." />
      ) : (
        <div className="space-y-8">
          <ZonasSection competitionId={competitionId} />
          <CampeoesSection competitionId={competitionId} />
          <AjustesSection competitionId={competitionId} />
        </div>
      )}
    </div>
  );
}

// ─── Zonas de classificação (CompetitionRule) ──────────────────────────────

function ZonasSection({ competitionId }: { competitionId: string }) {
  const { data: regras, isLoading } = useAdminCompetitionRules(competitionId);
  const { data: competicoes } = useAdminCompetitions();
  const { data: temporadas } = useAdminSeasons();
  const criar = useCreateCompetitionRule();
  const atualizar = useUpdateCompetitionRule();
  const excluir = useDeleteCompetitionRule();

  const temporadasDaCompeticao = useMemo(() => (temporadas ?? []).filter((s) => s.competition === competitionId), [temporadas, competitionId]);

  const [editando, setEditando] = useState<CompetitionRuleAdmin | null>(null);
  const [modalAberto, setModalAberto] = useState(false);
  const [form, setForm] = useState<CompetitionRuleFormInput>(() => valorInicialRegra(competitionId));
  const [erro, setErro] = useState<string | null>(null);

  function abrirCriacao() {
    setEditando(null);
    setForm(valorInicialRegra(competitionId));
    setErro(null);
    setModalAberto(true);
  }

  function abrirEdicao(r: CompetitionRuleAdmin) {
    setEditando(r);
    setForm(paraFormInputRegra(r));
    setErro(null);
    setModalAberto(true);
  }

  function atualizarCampo<K extends keyof CompetitionRuleFormInput>(campo: K, valor: CompetitionRuleFormInput[K]) {
    setForm((f) => ({ ...f, [campo]: valor }));
  }

  async function aoSubmeter(e: React.FormEvent) {
    e.preventDefault();
    setErro(null);
    try {
      if (editando) await atualizar.mutateAsync({ id: editando.id, input: form });
      else await criar.mutateAsync(form);
      setModalAberto(false);
    } catch {
      setErro("Não foi possível salvar a regra — confira os campos obrigatórios do tipo escolhido.");
    }
  }

  function handleExcluir(r: CompetitionRuleAdmin) {
    if (!window.confirm(`Excluir a regra "${r.description || r.rule_type}"?`)) return;
    excluir.mutate(r.id);
  }

  const ehCampeao = form.rule_type === "cup_winner";
  const salvando = criar.isPending || atualizar.isPending;

  return (
    <div>
      <div className="mb-3 flex items-center justify-between">
        <h3 className="font-serif text-base font-bold text-stone-900">Zonas de Classificação</h3>
        <button onClick={abrirCriacao} className="flex items-center gap-1.5 bg-stone-900 px-3 py-1.5 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700">
          <Plus className="h-3.5 w-3.5" /> Nova Regra
        </button>
      </div>
      <p className="mb-3 text-xs text-stone-400">
        Vagas em competições continentais, rebaixamento, repescagens... pintam a borda da linha na tabela de classificação pública. Sem temporada = vale para todas; com temporada, sobrescreve a regra padrão daquele tipo/faixa só naquele ano.
      </p>

      {isLoading ? (
        <LoadingState />
      ) : !regras || regras.length === 0 ? (
        <EmptyState title="Nenhuma regra cadastrada" />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
                <th className="py-2 text-left">Cor</th>
                <th className="py-2 text-left">Faixa/Origem</th>
                <th className="py-2 text-left">Tipo</th>
                <th className="py-2 text-left">Descrição</th>
                <th className="py-2 text-left">Temporada</th>
                <th className="w-10 py-2 text-center">Ações</th>
              </tr>
            </thead>
            <tbody>
              {regras.map((r) => (
                <tr key={r.id} className="border-b border-stone-100 hover:bg-stone-50">
                  <td className="py-2.5">
                    <span className="inline-block h-3.5 w-3.5" style={{ backgroundColor: r.color }} />
                  </td>
                  <td className="py-2.5 text-stone-600">
                    {r.rule_type === "cup_winner"
                      ? `Campeão: ${(competicoes ?? []).find((c) => c.id === r.source_competition)?.name ?? "—"}`
                      : `${r.position_from}º–${r.position_to}º`}
                  </td>
                  <td className="py-2.5 text-stone-500">{COMPETITION_RULE_TYPES.find((t) => t.id === r.rule_type)?.label ?? r.rule_type}</td>
                  <td className="py-2.5">
                    <button onClick={() => abrirEdicao(r)} className="font-semibold text-stone-900 hover:underline">
                      {r.description || "—"}
                    </button>
                  </td>
                  <td className="py-2.5 text-stone-500">{(temporadas ?? []).find((s) => s.id === r.season)?.name ?? "Todas"}</td>
                  <td className="py-2.5 text-center">
                    <button onClick={() => handleExcluir(r)} className="text-stone-400 hover:text-red-600" title="Excluir">
                      <Trash2 className="mx-auto h-4 w-4" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {modalAberto && (
        <AdminModal title={editando ? "Editar Regra" : "Nova Regra"} onClose={() => setModalAberto(false)}>
          <form onSubmit={aoSubmeter} className="space-y-4">
            <div>
              <label className={classeLabel}>Tipo de regra</label>
              <select className={classeInput} value={form.rule_type} onChange={(e) => atualizarCampo("rule_type", e.target.value as CompetitionRuleType)}>
                {COMPETITION_RULE_TYPES.map((t) => (
                  <option key={t.id} value={t.id}>{t.label}</option>
                ))}
              </select>
              <p className="mt-1 text-[11px] text-stone-400">{COMPETITION_RULE_TYPES.find((t) => t.id === form.rule_type)?.exemplo}</p>
            </div>

            {ehCampeao ? (
              <div>
                <label className={classeLabel}>Competição cujo campeão ganha esta zona</label>
                <select
                  className={classeInput}
                  value={form.source_competition ?? ""}
                  onChange={(e) => atualizarCampo("source_competition", e.target.value || null)}
                >
                  <option value="">Selecione...</option>
                  {(competicoes ?? []).map((c) => (
                    <option key={c.id} value={c.id}>{c.name}</option>
                  ))}
                </select>
                <p className="mt-1 text-[11px] text-stone-400">Precisa ter um "Campeão Declarado" cadastrado abaixo para valer.</p>
              </div>
            ) : (
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className={classeLabel}>Posição inicial</label>
                  <input
                    type="number" min={1} required className={classeInput}
                    value={form.position_from ?? ""}
                    onChange={(e) => atualizarCampo("position_from", Number(e.target.value))}
                  />
                </div>
                <div>
                  <label className={classeLabel}>Posição final</label>
                  <input
                    type="number" min={1} required className={classeInput}
                    value={form.position_to ?? ""}
                    onChange={(e) => atualizarCampo("position_to", Number(e.target.value))}
                  />
                </div>
              </div>
            )}

            <div>
              <label className={classeLabel}>Descrição (aparece na legenda da tabela)</label>
              <input required className={classeInput} placeholder='Ex.: "Libertadores", "Rebaixamento"' value={form.description} onChange={(e) => atualizarCampo("description", e.target.value)} />
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className={classeLabel}>Cor</label>
                <input type="color" className="h-9 w-full border border-stone-300" value={form.color} onChange={(e) => atualizarCampo("color", e.target.value)} />
              </div>
              <div>
                <label className={classeLabel}>Temporada (opcional)</label>
                <select className={classeInput} value={form.season ?? ""} onChange={(e) => atualizarCampo("season", e.target.value || null)}>
                  <option value="">Todas (regra padrão)</option>
                  {temporadasDaCompeticao.map((s) => (
                    <option key={s.id} value={s.id}>{s.name}</option>
                  ))}
                </select>
              </div>
            </div>

            <div>
              <label className={classeLabel}>Para qual competição dá vaga (opcional, só informativo)</label>
              <select className={classeInput} value={form.target_competition ?? ""} onChange={(e) => atualizarCampo("target_competition", e.target.value || null)}>
                <option value="">—</option>
                {(competicoes ?? []).map((c) => (
                  <option key={c.id} value={c.id}>{c.name}</option>
                ))}
              </select>
            </div>

            {form.target_competition && (
              <div>
                <label className={classeLabel}>Fase específica (opcional)</label>
                <input
                  className={classeInput}
                  list="target-stage-sugestoes"
                  placeholder='Ex.: "Qualificação 3" — em branco = fase de grupos direto'
                  value={form.target_stage}
                  onChange={(e) => atualizarCampo("target_stage", e.target.value)}
                />
                <datalist id="target-stage-sugestoes">
                  {TARGET_STAGE_SUGESTOES.map((s) => (
                    <option key={s} value={s} />
                  ))}
                </datalist>
                <p className="mt-1 text-[11px] text-stone-400">
                  Quando posições diferentes do mesmo campeonato entram em fases diferentes da competição-alvo — ex.: Brasileirão 1º-4º → Libertadores (fase de grupos), 5º-6º → Libertadores (Qualificação 3).
                </p>
              </div>
            )}

            {erro && <p className="border border-red-300 bg-red-50 p-2 text-xs text-red-700">{erro}</p>}

            <div className="flex items-center gap-3 border-t border-stone-200 pt-4">
              <button type="submit" disabled={salvando} className="bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50">
                {salvando ? "Salvando..." : editando ? "Salvar" : "Criar"}
              </button>
              <button type="button" onClick={() => setModalAberto(false)} className="text-sm font-semibold text-stone-500 hover:text-stone-900">
                Cancelar
              </button>
            </div>
          </form>
        </AdminModal>
      )}
    </div>
  );
}

// ─── Campeões declarados (CompetitionChampion) ─────────────────────────────

function CampeoesSection({ competitionId }: { competitionId: string }) {
  const { data: campeoes, isLoading } = useAdminCompetitionChampions(competitionId);
  const { data: temporadas } = useAdminSeasons();
  const criar = useCreateCompetitionChampion();
  const excluir = useDeleteCompetitionChampion();

  const temporadasDaCompeticao = useMemo(() => (temporadas ?? []).filter((s) => s.competition === competitionId), [temporadas, competitionId]);

  const [modalAberto, setModalAberto] = useState(false);
  const [form, setForm] = useState<CompetitionChampionFormInput>({ competition: competitionId, season: "", team_name: "" });
  const [erro, setErro] = useState<string | null>(null);

  function abrirCriacao() {
    setForm({ competition: competitionId, season: "", team_name: "" });
    setErro(null);
    setModalAberto(true);
  }

  async function aoSubmeter(e: React.FormEvent) {
    e.preventDefault();
    setErro(null);
    try {
      await criar.mutateAsync(form);
      setModalAberto(false);
    } catch {
      setErro("Não foi possível salvar (já existe um campeão cadastrado para essa temporada?).");
    }
  }

  function handleExcluir(id: string, nome: string) {
    if (!window.confirm(`Excluir o campeão "${nome}"?`)) return;
    excluir.mutate(id);
  }

  return (
    <div>
      <div className="mb-3 flex items-center justify-between">
        <h3 className="font-serif text-base font-bold text-stone-900">Campeões Declarados</h3>
        <button onClick={abrirCriacao} className="flex items-center gap-1.5 bg-stone-900 px-3 py-1.5 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700">
          <Plus className="h-3.5 w-3.5" /> Novo Campeão
        </button>
      </div>
      <p className="mb-3 text-xs text-stone-400">
        Alimenta as regras do tipo "Campeão de outra competição" — ex.: para o campeão da Copa do Brasil garantir vaga na Libertadores, declare aqui quem venceu a Copa do Brasil naquela temporada.
      </p>

      {isLoading ? (
        <LoadingState />
      ) : !campeoes || campeoes.length === 0 ? (
        <EmptyState title="Nenhum campeão declarado" />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
                <th className="py-2 text-left">Temporada</th>
                <th className="py-2 text-left">Campeão</th>
                <th className="w-10 py-2 text-center">Ações</th>
              </tr>
            </thead>
            <tbody>
              {campeoes.map((c) => (
                <tr key={c.id} className="border-b border-stone-100 hover:bg-stone-50">
                  <td className="py-2.5 text-stone-600">{(temporadas ?? []).find((s) => s.id === c.season)?.name ?? "—"}</td>
                  <td className="py-2.5 font-semibold text-stone-900">{c.team_name}</td>
                  <td className="py-2.5 text-center">
                    <button onClick={() => handleExcluir(c.id, c.team_name)} className="text-stone-400 hover:text-red-600" title="Excluir">
                      <Trash2 className="mx-auto h-4 w-4" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {modalAberto && (
        <AdminModal title="Novo Campeão" onClose={() => setModalAberto(false)}>
          <form onSubmit={aoSubmeter} className="space-y-4">
            <div>
              <label className={classeLabel}>Temporada</label>
              <select required className={classeInput} value={form.season} onChange={(e) => setForm((f) => ({ ...f, season: e.target.value }))}>
                <option value="">Selecione...</option>
                {temporadasDaCompeticao.map((s) => (
                  <option key={s.id} value={s.id}>{s.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className={classeLabel}>Time campeão</label>
              <input required className={classeInput} value={form.team_name} onChange={(e) => setForm((f) => ({ ...f, team_name: e.target.value }))} />
            </div>

            {erro && <p className="border border-red-300 bg-red-50 p-2 text-xs text-red-700">{erro}</p>}

            <div className="flex items-center gap-3 border-t border-stone-200 pt-4">
              <button type="submit" disabled={criar.isPending} className="bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50">
                {criar.isPending ? "Salvando..." : "Criar"}
              </button>
              <button type="button" onClick={() => setModalAberto(false)} className="text-sm font-semibold text-stone-500 hover:text-stone-900">
                Cancelar
              </button>
            </div>
          </form>
        </AdminModal>
      )}
    </div>
  );
}

// ─── Ajustes de tabela (StandingsAdjustment) ───────────────────────────────

function AjustesSection({ competitionId }: { competitionId: string }) {
  const { data: ajustes, isLoading } = useAdminStandingsAdjustments(competitionId);
  const { data: temporadas } = useAdminSeasons();
  const { data: times } = useAdminTeams();
  const criar = useCreateStandingsAdjustment();
  const excluir = useDeleteStandingsAdjustment();

  const temporadasDaCompeticao = useMemo(() => (temporadas ?? []).filter((s) => s.competition === competitionId), [temporadas, competitionId]);

  const [modalAberto, setModalAberto] = useState(false);
  const [form, setForm] = useState<StandingsAdjustmentFormInput>({ competition: competitionId, season: "", team: "", points_delta: 0, reason: "" });
  const [erro, setErro] = useState<string | null>(null);

  function abrirCriacao() {
    setForm({ competition: competitionId, season: "", team: "", points_delta: 0, reason: "" });
    setErro(null);
    setModalAberto(true);
  }

  async function aoSubmeter(e: React.FormEvent) {
    e.preventDefault();
    setErro(null);
    try {
      await criar.mutateAsync(form);
      setModalAberto(false);
    } catch {
      setErro("Não foi possível salvar o ajuste.");
    }
  }

  function handleExcluir(id: string) {
    if (!window.confirm("Excluir este ajuste de pontos?")) return;
    excluir.mutate(id);
  }

  return (
    <div>
      <div className="mb-3 flex items-center justify-between">
        <h3 className="font-serif text-base font-bold text-stone-900">Ajustes de Tabela</h3>
        <button onClick={abrirCriacao} className="flex items-center gap-1.5 bg-stone-900 px-3 py-1.5 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700">
          <Plus className="h-3.5 w-3.5" /> Novo Ajuste
        </button>
      </div>
      <p className="mb-3 text-xs text-stone-400">
        Pontos somados/subtraídos por fora do resultado das partidas — punição disciplinar (ex.: escalação irregular), decisão de tribunal esportivo, etc.
      </p>

      {isLoading ? (
        <LoadingState />
      ) : !ajustes || ajustes.length === 0 ? (
        <EmptyState title="Nenhum ajuste cadastrado" />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
                <th className="py-2 text-left">Temporada</th>
                <th className="py-2 text-left">Time</th>
                <th className="py-2 text-center">Pontos</th>
                <th className="py-2 text-left">Motivo</th>
                <th className="w-10 py-2 text-center">Ações</th>
              </tr>
            </thead>
            <tbody>
              {ajustes.map((a) => (
                <tr key={a.id} className="border-b border-stone-100 hover:bg-stone-50">
                  <td className="py-2.5 text-stone-600">{(temporadas ?? []).find((s) => s.id === a.season)?.name ?? "—"}</td>
                  <td className="py-2.5 font-semibold text-stone-900">{(times ?? []).find((t) => t.id === a.team)?.name ?? "—"}</td>
                  <td className={`py-2.5 text-center font-mono font-bold ${a.points_delta >= 0 ? "text-emerald-700" : "text-red-600"}`}>
                    {a.points_delta >= 0 ? `+${a.points_delta}` : a.points_delta}
                  </td>
                  <td className="py-2.5 text-stone-500">{a.reason || "—"}</td>
                  <td className="py-2.5 text-center">
                    <button onClick={() => handleExcluir(a.id)} className="text-stone-400 hover:text-red-600" title="Excluir">
                      <Trash2 className="mx-auto h-4 w-4" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {modalAberto && (
        <AdminModal title="Novo Ajuste de Tabela" onClose={() => setModalAberto(false)}>
          <form onSubmit={aoSubmeter} className="space-y-4">
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className={classeLabel}>Temporada</label>
                <select required className={classeInput} value={form.season} onChange={(e) => setForm((f) => ({ ...f, season: e.target.value }))}>
                  <option value="">Selecione...</option>
                  {temporadasDaCompeticao.map((s) => (
                    <option key={s.id} value={s.id}>{s.name}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className={classeLabel}>Time</label>
                <select required className={classeInput} value={form.team} onChange={(e) => setForm((f) => ({ ...f, team: e.target.value }))}>
                  <option value="">Selecione...</option>
                  {(times ?? []).map((t) => (
                    <option key={t.id} value={t.id}>{t.name}</option>
                  ))}
                </select>
              </div>
            </div>
            <div>
              <label className={classeLabel}>Pontos (negativo = punição)</label>
              <input
                type="number" required className={classeInput}
                value={form.points_delta}
                onChange={(e) => setForm((f) => ({ ...f, points_delta: Number(e.target.value) }))}
              />
            </div>
            <div>
              <label className={classeLabel}>Motivo</label>
              <input className={classeInput} value={form.reason} onChange={(e) => setForm((f) => ({ ...f, reason: e.target.value }))} />
            </div>

            {erro && <p className="border border-red-300 bg-red-50 p-2 text-xs text-red-700">{erro}</p>}

            <div className="flex items-center gap-3 border-t border-stone-200 pt-4">
              <button type="submit" disabled={criar.isPending} className="bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50">
                {criar.isPending ? "Salvando..." : "Criar"}
              </button>
              <button type="button" onClick={() => setModalAberto(false)} className="text-sm font-semibold text-stone-500 hover:text-stone-900">
                Cancelar
              </button>
            </div>
          </form>
        </AdminModal>
      )}
    </div>
  );
}
