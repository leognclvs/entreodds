import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useAdminCompetitions, useAdminTeams } from "@/hooks/useAdminCatalog";
import { api } from "@/lib/api";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";

type Logo = { slug: string; name: string; country: string; image_url: string; page_url: string };
export function LogosTab() {
  const teams = useAdminTeams(), competitions = useAdminCompetitions();
  const [kind, setKind] = useState<"team" | "competition">("team");
  const [id, setId] = useState("");
  const [country, setCountry] = useState("");
  const [query, setQuery] = useState("");
  const [search, setSearch] = useState<{ country: string; query: string; kind: string }>();
  const [message, setMessage] = useState("");
  const objects = kind === "team" ? teams.data : competitions.data;
  const selected = objects?.find((item) => item.id === id);
  const client = useQueryClient();
  const { data, isFetching, error } = useQuery({
    queryKey: ["football-logos", search], enabled: Boolean(search), retry: false,
    queryFn: async () => (await api.get<Logo[]>("/catalog/football-logos/", { params: { country: search?.country, q: search?.query, kind: search?.kind } })).data,
  });
  const save = useMutation({
    mutationFn: async (logo: Logo) => { await api.post(`/catalog/${kind === "team" ? "teams" : "competitions"}/${id}/football-logo/`, { country: logo.country, slug: logo.slug }); },
    onSuccess: () => {
      setMessage("Escudo salvo no cadastro e disponível na página pública.");
      client.invalidateQueries({ queryKey: ["admin-teams"] }); client.invalidateQueries({ queryKey: ["admin-competitions"] }); client.invalidateQueries({ queryKey: ["sofascore"] });
    },
    onError: (err) => setMessage((err as { response?: { data?: { detail?: string } } }).response?.data?.detail ?? "Não foi possível salvar o escudo."),
  });
  return <div>
    <p className="mb-4 text-sm text-stone-500">Escudos de <a className="underline" href="https://football-logos.cc/" target="_blank" rel="noreferrer">football-logos.cc</a>. Escolha o time ou campeonato e confira o escudo antes de substituir. Também é possível enviar um arquivo ou colar uma URL na edição do cadastro.</p>
    <div className="grid gap-3 sm:grid-cols-2">
      <label><span className={classeLabel}>Tipo</span><select className={classeInput} value={kind} onChange={(e) => { setKind(e.target.value as typeof kind); setId(""); setSearch(undefined); }}><option value="team">Time</option><option value="competition">Campeonato</option></select></label>
      <label><span className={classeLabel}>Cadastro</span><select className={classeInput} value={id} onChange={(e) => { const object = objects?.find((item) => item.id === e.target.value); setId(e.target.value); setCountry(object?.country ?? ""); setQuery(object?.name ?? ""); setSearch(undefined); setMessage(""); }}><option value="">Selecione</option>{objects?.map((item) => <option key={item.id} value={item.id}>{item.name} · {item.country || "sem país"}</option>)}</select></label>
    </div>
    {selected?.logo && <div className="my-4 flex items-center gap-3"><img src={selected.logo} alt={`Escudo atual de ${selected.name}`} className="h-16 w-16 object-contain" /><span className="text-xs text-stone-500">Escudo atual</span></div>}
    <form className="my-4 flex flex-wrap gap-3" onSubmit={(e) => { e.preventDefault(); setSearch({ country, query, kind }); }}>
      <label><span className={classeLabel}>País na fonte</span><input required className={classeInput} placeholder="England, Brazil, Spain..." value={country} onChange={(e) => setCountry(e.target.value)} /></label>
      <label className="grow"><span className={classeLabel}>Nome do escudo</span><input className={classeInput} value={query} onChange={(e) => setQuery(e.target.value)} /></label>
      <button disabled={!id || isFetching} className="self-end bg-stone-900 px-4 py-2 text-sm text-paper">{isFetching ? "Buscando..." : "Buscar escudos"}</button>
    </form>
    {message && <p role="status" className="mb-3 text-sm">{message}</p>}
    {error && <p role="alert" className="text-sm text-red-600">{(error as { response?: { data?: { detail?: string } } }).response?.data?.detail ?? "Não foi possível consultar os escudos."}</p>}
    {data && !data.length && <p className="text-sm text-stone-500">Nenhum escudo encontrado. Tente um nome mais curto ou outro país.</p>}
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">{data?.slice(0, 80).map((logo) => <div key={logo.slug} className="flex flex-col items-center border border-stone-200 p-3 text-center text-sm">
      <img src={logo.image_url} loading="lazy" alt={logo.name} className="mb-2 h-20 w-20 object-contain" /><span>{logo.name}</span>
      <a className="my-2 text-xs text-stone-500 underline" href={logo.page_url} target="_blank" rel="noreferrer">Ver fonte</a>
      <button disabled={save.isPending || !id} className="mt-auto border border-stone-300 px-2 py-1 text-xs" onClick={() => { if (!selected?.logo || window.confirm(`Substituir o escudo de ${selected.name}?`)) save.mutate(logo); }}>Usar este escudo</button>
    </div>)}</div>
    {data && data.length > 80 && <p className="mt-3 text-xs text-stone-500">Mostrando 80 de {data.length}. Refine o nome para encontrar o escudo.</p>}
  </div>;
}
