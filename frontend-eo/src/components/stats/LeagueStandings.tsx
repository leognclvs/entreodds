import { useState } from "react";
import { useSeasonProbabilities } from "@/hooks/useSofascore";
import type { TeamStanding } from "@/types/catalog";
import { StandingsTable } from "./StandingsTable";

export function LeagueStandings({ slug, standings }: { slug: string; standings: TeamStanding[] }) {
  const [mode, setMode] = useState("table");
  const { data, isLoading, isError } = useSeasonProbabilities(slug, mode === "probabilities");
  return <div>
    <div className="mb-4 flex flex-wrap items-center gap-2" role="group" aria-label="Visualização da classificação">
      {[{ id: "table", label: "Pontos e resultados" }, { id: "probabilities", label: "Probabilidades" }].map(item => <button key={item.id} type="button" aria-pressed={mode === item.id} onClick={() => setMode(item.id)} className={`border px-3 py-2 text-xs font-semibold uppercase ${mode === item.id ? "border-stone-900 bg-stone-900 text-paper" : "border-stone-200 text-stone-500 hover:border-stone-500"}`}>{item.label}</button>)}
    </div>
    {mode === "table" ? <StandingsTable standings={standings} /> : isLoading ? <p role="status" className="py-8 text-center text-sm text-stone-500">Calculando as probabilidades da temporada…</p> : isError || !data?.available ? <p role="status" className="border border-stone-200 p-4 text-sm text-stone-500">{isError ? "Não foi possível carregar as probabilidades. Tente novamente em instantes." : data?.reason ?? "Projeção indisponível."}</p> : <>
      <p className="mb-3 text-xs text-stone-500">{data.simulations?.toLocaleString("pt-BR")} {data.simulations === 1 ? "cenário calculado" : "simulações"} · {data.remaining_matches} {data.remaining_matches === 1 ? "partida restante" : "partidas restantes"}{data.fetched_at && ` · Atualizado em ${new Date(data.fetched_at).toLocaleString("pt-BR", { timeZone: "America/Sao_Paulo", dateStyle: "short", timeStyle: "short" })}`}</p>
      {!!data.live_matches && <p className="mb-3 flex items-center gap-1.5 text-xs font-medium text-red-600"><span aria-hidden="true" className="live-clock-pulse h-1.5 w-1.5 rounded-full bg-red-500" />Probabilidades ao vivo · {data.live_matches} {data.live_matches === 1 ? "jogo em andamento" : "jogos em andamento"} · Placar e tempo restante considerados</p>}
      <p className="mb-3 text-xs text-stone-500">Projeções experimentais. O modelo ainda não tem validação histórica de calibração.</p>
      <StandingsTable standings={standings} probabilities={data} />
      {data.sample_games_min != null && <p className="mt-3 text-xs text-stone-500">Base atual: {data.sample_games_min === data.sample_games_max ? data.sample_games_min : `${data.sample_games_min} a ${data.sample_games_max}`} de {data.season_games_per_team} jogos por time.{!!data.remaining_matches && " As estimativas consideram a incerteza do desempenho observado."}</p>}
      <details className="mt-4 text-xs leading-relaxed text-stone-500"><summary className="cursor-pointer font-semibold">Como são calculadas as probabilidades</summary><div className="mt-2 space-y-2">{data.notes?.map(note => <p key={note}>{note}</p>)}{data.regulation_url && <a href={data.regulation_url} target="_blank" rel="noreferrer" className="inline-block underline">Consultar regulamento</a>}</div></details>
    </>}
  </div>;
}
