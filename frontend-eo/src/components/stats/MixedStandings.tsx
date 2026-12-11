import { useState, type ReactNode } from "react";

import { useMixedProjection, type MixedProjection } from "@/hooks/useSofascore";

/** Percentual exibido: 0% e 100% só quando o resultado está definido (`certainties`); no resto, extremos viram <0,1 / >99,9. */
function percentual(valor: number, provado: boolean): string {
  if (provado) return `${valor * 100}%`;
  if (valor < 0.001) return "<0,1%";
  if (valor > 0.999) return ">99,9%";
  return `${(valor * 100).toLocaleString("pt-BR", { maximumFractionDigits: 1 })}%`;
}

function Calor({ valor, provado }: { valor: number; provado: boolean }) {
  return (
    <td className="px-3 py-2 text-center font-mono text-xs" style={{ background: `color-mix(in srgb, #059669 ${Math.round(valor * 55)}%, transparent)` }}>
      {percentual(valor, provado)}
    </td>
  );
}

function Grupo({ nome, data, ids }: { nome: string; data: MixedProjection; ids: string[] }) {  // nome vazio = tabela única
  const nomes = data.team_names ?? {};
  const linhas = (data.teams ?? [])
    .filter((t) => ids.includes(t.team_id))
    .sort((a, b) => (b.probabilities.champion ?? 0) - (a.probabilities.champion ?? 0) || (b.probabilities.qualify ?? 0) - (a.probabilities.qualify ?? 0));
  return (
    <section className="mb-8">
      <h3 className="mb-2 text-xs font-bold tracking-widest text-stone-500 uppercase">{nome ? `Grupo ${nome}` : "Fase de pontos"}</h3>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b-2 border-stone-900 text-xs font-bold">
              <th className="py-2 text-left">Time</th>
              {data.columns?.map((c) => <th key={c.id} className="min-w-28 px-3 py-2 text-center">{c.label}</th>)}
            </tr>
          </thead>
          <tbody>
            {linhas.map((t) => (
              <tr key={t.team_id} className="border-b border-stone-100">
                <td className="py-2 font-semibold">{nomes[t.team_id] ?? t.team_id}</td>
                {data.columns?.map((c) => <Calor key={c.id} valor={t.probabilities[c.id] ?? 0} provado={Boolean(t.certainties?.[c.id])} />)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function Confrontos({ data }: { data: MixedProjection }) {
  return (
    <section>
      <h3 className="mb-3 text-xs font-bold tracking-widest text-stone-500 uppercase">Confrontos</h3>
      <div className="grid gap-6 md:grid-cols-2">
        {data.rounds?.map((r) => (
          <div key={r.id}>
            <p className="mb-2 font-serif text-base font-semibold">{r.name}</p>
            <ul className="space-y-2">
              {r.ties.map((id) => {
                const opcoes = data.ties?.[id] ?? [];
                const original = data.tie_results?.[id];
                if (original) return (
                  <li key={id} className="border border-stone-200 p-3 text-sm">
                    <p><strong>{original.first}</strong> <span className="text-stone-400">x</span> <strong>{original.second}</strong></p>
                    <p className="mt-1 text-xs text-stone-500" title="Calculada com os resultados anteriores ao primeiro jogo do confronto">
                      Probabilidade original de avançar: <strong className="text-stone-700">{original.first.split(" ")[0]} {percentual(original.original_first, false)}</strong> · <strong className="text-stone-700">{original.second.split(" ")[0]} {percentual(original.original_second, false)}</strong>
                    </p>
                    {original.winner && <p className="mt-1 text-xs text-stone-500">Avançou: <strong className="text-stone-800">{original.winner}</strong></p>}
                  </li>
                );
                return (
                  <li key={id} className="border border-stone-200 p-3 text-sm">
                    {opcoes.slice(0, 3).map((o) => (
                      <p key={`${o.first}-${o.second}`} className="flex flex-wrap items-baseline justify-between gap-x-3">
                        <span><strong>{o.first}</strong> <span className="text-stone-400">x</span> <strong>{o.second}</strong></span>
                        <span className="font-mono text-xs text-stone-500">
                          {o.probability < 0.999 && `${percentual(o.probability, false)} de chance de ocorrer · `}
                          {percentual(o.advance_first, false)} {o.first} avança
                        </span>
                      </p>
                    ))}
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </div>
    </section>
  );
}

/** Classificação de campeonato misto (grupos + mata-mata) com alternância entre a tabela e as probabilidades. */
export function MixedStandings({ slug, children }: { slug: string; children: ReactNode }) {
  const [modo, setModo] = useState("tabela");
  const { data, isLoading, isError } = useMixedProjection(slug, modo === "probabilidades");
  const grupos = new Map<string, string[]>();
  for (const [id, grupo] of Object.entries(data?.groups ?? {})) grupos.set(grupo ?? "", [...(grupos.get(grupo ?? "") ?? []), id]);
  return (
    <div>
      <div className="mb-4 flex flex-wrap items-center gap-2" role="group" aria-label="Visualização da classificação">
        {[{ id: "tabela", label: "Pontos e resultados" }, { id: "probabilidades", label: "Probabilidades" }].map((item) => (
          <button key={item.id} type="button" aria-pressed={modo === item.id} onClick={() => setModo(item.id)}
            className={`border px-3 py-2 text-xs font-semibold uppercase ${modo === item.id ? "border-stone-900 bg-stone-900 text-paper" : "border-stone-200 text-stone-500 hover:border-stone-500"}`}>
            {item.label}
          </button>
        ))}
      </div>
      {modo === "tabela" ? children : isLoading ? (
        <p role="status" className="py-8 text-center text-sm text-stone-500">Calculando as probabilidades…</p>
      ) : isError || !data?.available ? (
        <p role="status" className="border border-stone-200 p-4 text-sm text-stone-500">{isError ? "Não foi possível carregar as probabilidades." : data?.reason ?? "Projeção indisponível."}</p>
      ) : (
        <>
          <p className="mb-3 text-xs text-stone-500">
            {data.simulations?.toLocaleString("pt-BR")} {data.simulations === 1 ? "cenário (resultado definido)" : "simulações"} · {data.remaining_matches} partidas da fase de pontos restantes · Projeção experimental, sem validação histórica de calibração.
            {data.fetched_at && <> · Dados coletados em {new Date(data.fetched_at).toLocaleString("pt-BR", { timeZone: "America/Sao_Paulo", dateStyle: "short", timeStyle: "short" })}</>}
          </p>
          {Array.from(grupos.entries()).sort(([a], [b]) => a.localeCompare(b)).map(([nome, ids]) => <Grupo key={nome} nome={nome} data={data} ids={ids} />)}
          <Confrontos data={data} />
          <details className="mt-6 text-xs leading-relaxed text-stone-500">
            <summary className="cursor-pointer font-semibold">Como são calculadas as probabilidades</summary>
            <div className="mt-2 space-y-2">{data.notes?.map((n) => <p key={n}>{n}</p>)}</div>
            {data.regulation_url && <a href={data.regulation_url} target="_blank" rel="noreferrer" className="mt-2 inline-block underline">Consultar regulamento</a>}
          </details>
        </>
      )}
    </div>
  );
}
