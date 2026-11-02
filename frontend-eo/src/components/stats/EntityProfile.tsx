import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "@/lib/api";
import { formatDataBR, formatHoraBR } from "@/lib/format";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { PlayerAvatar } from "@/components/ui/PlayerAvatar";
import { TeamLogo } from "@/components/ui/TeamLogo";
import type { MatchListItem, Player } from "@/types/catalog";

interface Metric { key: string; label: string; unit: string; total: number | null; average: number; samples: number }
interface Profile {
  entity: { id: string; name: string; kind: string; logo?: string; photo?: string; position?: string; number?: number; nationality?: string; stadium?: string; country?: string; team_name?: string; team_route?: string; slug?: string };
  filters: { competitions: { id: string; name: string }[]; seasons: { id: string; name: string; competition: string }[] };
  groups: { competition: string; competition_name: string; season: string; season_name: string; matches: number; metrics: Metric[] }[];
  matches: MatchListItem[];
  squad?: (Player & { slug?: string })[];
  coverage_notice: string;
}

const format = (value: number) => value.toLocaleString("pt-BR", { maximumFractionDigits: 2 });

export function EntityProfile({ kind, identifier }: { kind: "players" | "teams" | "referees"; identifier?: string }) {
  const [competition, setCompetition] = useState("");
  const [season, setSeason] = useState("");
  const [mode, setMode] = useState<"average" | "total">("average");
  const [search, setSearch] = useState("");
  const [tab, setTab] = useState("statistics");
  const { data, isPending, isError } = useQuery({
    queryKey: ["catalog", "profile", kind, identifier, competition, season],
    queryFn: async () => (await api.get<Profile>(`/catalog/profiles/${kind}/${encodeURIComponent(identifier ?? "")}/`, { params: { competition: competition || undefined, season: season || undefined } })).data,
    enabled: Boolean(identifier),
  });
  const navigate = useNavigate();
  const slug = data?.entity.slug;
  // Endereço legível: /times/liverpool-fc em vez de /times/44 (links antigos continuam valendo e são trocados aqui).
  useEffect(() => {
    if (slug && identifier && slug !== identifier) navigate(`/${kind === "teams" ? "times" : "jogadores"}/${slug}`, { replace: true });
  }, [slug, identifier, kind, navigate]);
  if (isPending) return <LoadingState />;
  if (isError || !data) return <EmptyState title="Perfil não encontrado" description="Não foi possível carregar os dados deste perfil." />;
  const entity = data.entity;
  return <div className="mx-auto max-w-5xl">
    <header className="mb-6 flex items-center gap-4 border-b border-stone-200 pb-6">
      {kind === "teams" ? <TeamLogo name={entity.name} logoUrl={entity.logo} size={64} /> : entity.photo ? <img src={entity.photo} alt="" className="h-16 w-16 rounded-full object-cover" /> : <span className="flex h-16 w-16 shrink-0 items-center justify-center rounded-full bg-stone-100 font-serif text-2xl font-bold text-stone-600">{entity.name.charAt(0)}</span>}
      <div><p className="text-[10px] uppercase tracking-widest text-stone-400">{kind === "players" ? "Jogador" : kind === "referees" ? "Árbitro" : "Time"}</p><h1 className="font-serif text-2xl font-bold text-stone-900 sm:text-3xl">{entity.name}</h1>
        <p className="mt-1 text-sm text-stone-500">{[entity.position, entity.number != null ? `#${entity.number}` : null, entity.nationality, entity.country, entity.stadium].filter(Boolean).join(" · ")}</p>
        {entity.team_route && <Link className="text-sm text-stone-500 hover:underline" to={`/times/${entity.team_route}`}>{entity.team_name}</Link>}
      </div>
    </header>
    <div className="mb-5 flex flex-wrap gap-4">
      <label className="flex min-w-48 flex-col gap-1 text-xs text-stone-500">Campeonato<select value={competition} onChange={e => { setCompetition(e.target.value); setSeason(""); }} className="border border-stone-200 bg-paper px-3 py-2 text-sm text-stone-900"><option value="">Todos os campeonatos disponíveis</option>{data.filters.competitions.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
      <label className="flex min-w-40 flex-col gap-1 text-xs text-stone-500">Temporada<select value={season} onChange={e => setSeason(e.target.value)} className="border border-stone-200 bg-paper px-3 py-2 text-sm text-stone-900"><option value="">Todas as temporadas disponíveis</option>{data.filters.seasons.filter(s => !competition || s.competition === competition).map(s => <option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
    </div>
    <nav className="mb-6 flex gap-5 border-b border-stone-200" aria-label="Perfil">
      {[["statistics", "Estatísticas"], ["matches", "Partidas"], ...(data.squad ? [["squad", "Elenco"]] : [])].map(([key, name]) => <button key={key} onClick={() => setTab(key)} className={`pb-3 text-sm font-semibold ${tab === key ? "border-b-2 border-stone-900 text-stone-900" : "text-stone-400"}`}>{name}</button>)}
    </nav>
    {tab === "statistics" && <>
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3"><div className="flex gap-1 border border-stone-200 p-1">{(["average", "total"] as const).map(value => <button key={value} onClick={() => setMode(value)} className={`px-3 py-1.5 text-xs font-semibold ${mode === value ? "bg-stone-900 text-white" : "text-stone-500"}`}>{value === "average" ? "Média por jogo" : "Totais"}</button>)}</div><input type="search" value={search} onChange={e => setSearch(e.target.value)} placeholder="Buscar estatística" aria-label="Buscar estatística" className="border border-stone-200 bg-paper px-3 py-2 text-sm" /></div>
      <p className="mb-5 text-xs leading-relaxed text-stone-500">{data.coverage_notice} Notas e percentuais são médias; não são somados.</p>
      {data.groups.length === 0 && <EmptyState title="Sem dados neste recorte" />}
      {data.groups.map(group => <section key={group.season} className="mb-8">
        <div className="mb-4 flex items-baseline justify-between gap-3 border-b border-stone-200 pb-3"><h2 className="font-serif text-lg font-bold text-stone-900">{group.competition_name} <span className="font-sans text-sm font-normal text-stone-500">· {group.season_name}</span></h2><span className="text-xs text-stone-500">{group.matches} jogos com dados</span></div>
        {group.metrics.length === 0 ? <EmptyState title="Estatísticas individuais ainda não coletadas" description="O perfil está cadastrado; as médias aparecerão quando houver dados publicados das partidas." /> : <dl className="grid gap-x-8 sm:grid-cols-2">{group.metrics.filter(m => m.label.toLocaleLowerCase().includes(search.toLocaleLowerCase()) || m.key.toLowerCase().includes(search.toLowerCase())).map(m => <div key={m.key} className="flex items-center justify-between gap-3 border-b border-stone-100 py-3"><dt className="text-sm text-stone-600">{m.label}<span className="block text-[10px] text-stone-400">Amostra: {m.samples} jogos</span></dt><dd className="shrink-0 font-mono text-lg font-bold text-stone-900">{format(mode === "total" && m.total != null ? m.total : m.average)}{m.unit}{mode === "total" && m.total == null && <span className="block text-right font-sans text-[9px] font-normal text-stone-400">média</span>}</dd></div>)}</dl>}
      </section>)}
    </>}
    {tab === "matches" && <div>{data.matches.length === 0 && <EmptyState title="Sem partidas com dados neste recorte" />}{[...data.matches].sort((a, b) => b.date.localeCompare(a.date)).map(m => <Link key={m.id} to={`/partidas/${m.id}`} className="grid grid-cols-[4rem_1fr_auto] items-center gap-3 border-b border-stone-100 py-3 text-sm"><span className="text-xs text-stone-400">{formatDataBR(m.date)}</span><span className="text-stone-700">{m.home_team_name} × {m.away_team_name}</span><span className="font-mono font-bold text-stone-900">{m.status === "scheduled" ? (m.kickoff_tbc ? "A confirmar" : formatHoraBR(m.date)) : `${m.home_score} – ${m.away_score}`}</span></Link>)}</div>}
    {tab === "squad" && <div className="grid gap-x-6 sm:grid-cols-2">{data.squad?.map(p => <Link key={p.id} to={`/jogadores/${p.slug || p.id}`} className="flex items-center justify-between gap-3 border-b border-stone-100 py-2.5 text-sm"><span className="flex min-w-0 items-center gap-3 font-semibold text-stone-800"><PlayerAvatar photo={p.photo} name={p.name} className="h-9 w-9" /><span className="truncate">{p.name}</span></span><span className="text-stone-400">{p.position} {p.number != null && `· #${p.number}`}</span></Link>)}</div>}
  </div>;
}
