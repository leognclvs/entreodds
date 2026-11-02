import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AdminModal } from "@/components/admin/AdminModal";
import { LoadingState } from "@/components/ui/LoadingState";
import { useAdminCompetitions, useAdminPlayers, useAdminSeasons, useAdminTeams } from "@/hooks/useAdminCatalog";
import { api } from "@/lib/api";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";

type Reference = "teams" | "players" | "competitions" | "seasons";
type Field = { key: string; label: string; type?: "number" | "date" | "textarea"; ref?: Reference; required?: boolean };
type Kind = "countries" | "player-transfers" | "competition-seasons" | "team-seasons" | "player-seasons";
type Row = Record<string, unknown> & { id: string };
const CONFIG: Record<Kind, { name: string; fields: Field[] }> = {
  countries: { name: "País", fields: [{ key: "name", label: "Nome", required: true }, { key: "svg_icon", label: "Bandeira em SVG (opcional)", type: "textarea" }] },
  "player-transfers": { name: "Transferência", fields: [
    { key: "player", label: "Jogador", ref: "players", required: true },
    { key: "from_team", label: "Time de origem", ref: "teams" }, { key: "to_team", label: "Time de destino", ref: "teams" },
    { key: "season", label: "Temporada", ref: "seasons" }, { key: "transfer_date", label: "Data", type: "date" },
    { key: "notes", label: "Observações", type: "textarea" },
  ] },
  "competition-seasons": { name: "Competição × temporada", fields: [
    { key: "competition", label: "Competição", ref: "competitions", required: true }, { key: "season", label: "Temporada", ref: "seasons", required: true },
  ] },
  "team-seasons": { name: "Time × temporada", fields: [
    { key: "team", label: "Time", ref: "teams", required: true }, { key: "season", label: "Temporada", ref: "seasons", required: true },
    { key: "competition", label: "Competição", ref: "competitions" }, { key: "division", label: "Divisão ou grupo" },
  ] },
  "player-seasons": { name: "Jogador × temporada", fields: [
    { key: "player", label: "Jogador", ref: "players", required: true }, { key: "team", label: "Time", ref: "teams", required: true },
    { key: "season", label: "Temporada", ref: "seasons", required: true }, { key: "jersey_number", label: "Camisa", type: "number" },
  ] },
};

export function RelatedRecordsTab({ initial = "player-transfers", memberships = false }: { initial?: Kind; memberships?: boolean }) {
  const [kind, setKind] = useState<Kind>(initial);
  const [page, setPage] = useState(1);
  const [filter, setFilter] = useState<Record<string, string>>({});
  const [editing, setEditing] = useState<Row | null | undefined>(undefined);
  const [form, setForm] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const teams = useAdminTeams(), players = useAdminPlayers(), competitions = useAdminCompetitions(), seasons = useAdminSeasons();
  const refs: Record<Reference, { id: string; name: string }[]> = {
    teams: teams.data ?? [], players: (players.data ?? []).map((p) => ({ id: p.id, name: `${p.name}${p.team_name ? ` · ${p.team_name}` : ""}` })),
    competitions: competitions.data ?? [], seasons: (seasons.data ?? []).map((s) => ({ id: s.id, name: `${competitions.data?.find((c) => c.id === s.competition)?.name ?? ""} · ${s.name}` })),
  };
  const config = CONFIG[kind];
  const client = useQueryClient();
  const { data, isLoading, isError } = useQuery({
    queryKey: ["catalog-related", kind, page, filter],
    queryFn: async () => (await api.get<{ count: number; next: string | null; previous: string | null; results: Row[] }>(`/catalog/${kind}/`, { params: { page, ...filter } })).data,
  });
  function open(row: Row | null) {
    setEditing(row);
    setError("");
    setForm(Object.fromEntries(config.fields.map((f) => {
      let value = row?.[f.key] == null ? "" : String(row[f.key]);
      if (f.key === "notes" && row?.source_key && value.startsWith("{")) {
        try { const raw = JSON.parse(value); value = raw.type ? `Transferência: ${raw.type}` : "Transferência importada do Sofascore"; } catch { /* Keep existing notes. */ }
      }
      return [f.key, value];
    })));
  }
  const save = useMutation({
    mutationFn: async () => {
      const payload = Object.fromEntries(config.fields.map((f) => [f.key, (f.ref || f.type === "date" || f.type === "number") && !form[f.key] ? null : f.type === "number" ? Number(form[f.key]) : form[f.key] ?? ""]));
      if (editing) await api.patch(`/catalog/${kind}/${editing.id}/`, payload);
      else await api.post(`/catalog/${kind}/`, payload);
    },
    onSuccess: () => { setEditing(undefined); client.invalidateQueries({ queryKey: ["catalog-related"] }); client.invalidateQueries({ queryKey: ["sofascore"] }); },
    onError: (err) => setError(JSON.stringify((err as { response?: { data?: unknown } }).response?.data ?? "Não foi possível salvar.")),
  });
  const remove = useMutation({
    mutationFn: async (id: string) => { await api.delete(`/catalog/${kind}/${id}/`); },
    onSuccess: () => { setPage(1); client.invalidateQueries({ queryKey: ["catalog-related"] }); client.invalidateQueries({ queryKey: ["sofascore"] }); },
    onError: () => setError("Não foi possível excluir o registro."),
  });
  return <div>
    {memberships && <select aria-label="Tipo de vínculo" className={`${classeInput} mb-4`} value={kind} onChange={(e) => { setKind(e.target.value as Kind); setPage(1); setFilter({}); }}>
      <option value="competition-seasons">Competições × temporadas</option><option value="team-seasons">Times × temporadas</option><option value="player-seasons">Jogadores × temporadas</option>
    </select>}
    <div className="mb-4 flex flex-wrap items-center gap-3">
      {config.fields.filter((f) => f.ref).map((f) => <select key={f.key} aria-label={`Filtrar por ${f.label}`} className="max-w-56 border border-stone-300 bg-paper p-2 text-xs" value={filter[f.key] ?? ""} onChange={(e) => { setPage(1); setFilter((previous) => { const next = { ...previous }; if (e.target.value) next[f.key] = e.target.value; else delete next[f.key]; return next; }); }}>
        <option value="">{f.label}: todos</option>{refs[f.ref!].map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
      </select>)}
      <button className="ml-auto bg-stone-900 px-3 py-2 text-xs font-semibold text-paper" onClick={() => open(null)}>Adicionar {config.name.toLowerCase()}</button>
    </div>
    {error && <p role="alert" className="mb-3 text-sm text-red-600">{error}</p>}
    {isLoading ? <LoadingState /> : isError ? <p role="alert">Falha ao carregar os registros.</p> : <>
      <p className="mb-2 text-xs text-stone-500">{data?.count ?? 0} registros</p>
      <div className="overflow-x-auto"><table className="w-full text-sm"><thead><tr>{config.fields.filter((f) => f.type !== "textarea").map((f) => <th className="py-2 text-left" key={f.key}>{f.label}</th>)}<th>Ações</th></tr></thead><tbody>
        {data?.results.map((row) => <tr key={row.id} className="border-t border-stone-200">{config.fields.filter((f) => f.type !== "textarea").map((f) => <td className="py-2 pr-3" key={f.key}>{f.ref ? refs[f.ref].find((item) => item.id === row[f.key])?.name ?? "—" : String(row[f.key] ?? "—")}</td>)}<td className="whitespace-nowrap py-2">
          <button className="mr-3 underline" onClick={() => open(row)}>Editar</button><button disabled={remove.isPending} className="text-red-600" onClick={() => { if (window.confirm(`Excluir este registro de ${config.name.toLowerCase()}?`)) remove.mutate(row.id); }}>Excluir</button>
        </td></tr>)}
      </tbody></table></div>
      {!data?.results.length && <p className="py-5 text-sm text-stone-500">Nenhum registro encontrado.</p>}
      <div className="mt-4 flex items-center gap-3 text-sm"><button disabled={!data?.previous} onClick={() => setPage((p) => p - 1)}>Anterior</button><span>Página {page}</span><button disabled={!data?.next} onClick={() => setPage((p) => p + 1)}>Próxima</button></div>
    </>}
    {editing !== undefined && <AdminModal title={`${editing ? "Editar" : "Adicionar"} ${config.name}`} onClose={() => setEditing(undefined)}><form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
      {config.fields.map((f) => <label className="block" key={f.key}><span className={classeLabel}>{f.label}</span>{f.ref ? <select required={f.required} className={classeInput} value={form[f.key] ?? ""} onChange={(e) => setForm({ ...form, [f.key]: e.target.value })}><option value="">— Selecione —</option>{refs[f.ref].map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select>
        : f.type === "textarea" ? <textarea className={classeInput} rows={3} value={form[f.key] ?? ""} onChange={(e) => setForm({ ...form, [f.key]: e.target.value })} />
        : <input required={f.required} type={f.type ?? "text"} className={classeInput} value={form[f.key] ?? ""} onChange={(e) => setForm({ ...form, [f.key]: e.target.value })} />}</label>)}
      <button disabled={save.isPending} className="bg-stone-900 px-4 py-2 text-sm text-paper">{save.isPending ? "Salvando..." : "Salvar"}</button>
    </form></AdminModal>}
  </div>;
}
