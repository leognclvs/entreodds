import { useState } from "react";

import { api } from "@/lib/api";
import { useStudioOptions } from "@/hooks/useStudio";
import { forecastPercent, useRunner, type Forecast } from "./shared";
import { Aviso, Vazio, botao, botaoPrimario, controle } from "./ui";

type Placar = [string, string];

const ATALHOS: { nome: string; placar: Placar }[] = [
  { nome: "Casa vence", placar: ["1", "0"] },
  { nome: "Empate", placar: ["0", "0"] },
  { nome: "Fora vence", placar: ["0", "1"] },
];

function formatarData(iso: string) {
  return new Date(iso).toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
}

/** Tom de fundo proporcional à probabilidade, para a tabela de chances virar um mapa de calor. */
function calor(p: number) {
  return { background: `color-mix(in srgb, #059669 ${Math.round(Math.min(1, p) * 55)}%, transparent)` };
}

export function Cenarios({ permitido }: { permitido: boolean }) {
  const { busy, error, run } = useRunner();
  const [liga, setLiga] = useState("");
  const [placares, setPlacares] = useState<Record<string, Placar>>({});
  const [previsao, setPrevisao] = useState<Forecast | null>(null);
  const opcoes = useStudioOptions("teams", "", liga);
  const jogos = opcoes.data?.fixtures ?? [];
  const definidos = Object.values(placares).filter((par) => par.every((v) => v !== "")).length;

  const definir = (id: string, par: Placar | null) =>
    setPlacares((atual) => {
      const novo = { ...atual };
      if (par) novo[id] = par;
      else delete novo[id];
      return novo;
    });
  const calcular = () =>
    run(async () => {
      const escolhidos = Object.fromEntries(
        Object.entries(placares).filter(([, par]) => par.every((v) => v !== "")).map(([id, par]) => [id, par.map(Number)]),
      );
      setPrevisao((await api.post("/studio/scenario/", { league: liga, scores: escolhidos })).data);
    });

  return (
    <div>
      <h2 className="font-serif text-xl font-semibold">E se o jogo terminar assim?</h2>
      <p className="mt-1 mb-5 max-w-2xl text-sm text-stone-500">
        Defina placares finais hipotéticos. O cálculo aplica as regras cadastradas e simula os demais jogos, preservando os resultados oficiais.
      </p>
      {error && <Aviso tipo="erro">{error}</Aviso>}

      <select
        aria-label="Campeonato do cenário"
        className={`${controle} mb-5 max-w-lg`}
        value={liga}
        onChange={(e) => { setLiga(e.target.value); setPlacares({}); setPrevisao(null); }}
      >
        <option value="">Selecione o campeonato e a temporada</option>
        {opcoes.data?.leagues.map((l) => <option key={l.slug} value={l.slug}>{l.name || l.slug}</option>)}
      </select>

      {liga && (
        <section className="mb-5 border border-stone-200">
          <header className="flex flex-wrap items-center justify-between gap-2 border-b border-stone-200 bg-stone-50 px-4 py-2">
            <p className="text-xs text-stone-500">
              <strong className="text-stone-900">{definidos}</strong> de {jogos.length} jogos com placar hipotético
            </p>
            <button className="text-xs font-semibold text-stone-600 underline disabled:opacity-40" disabled={!definidos} onClick={() => setPlacares({})}>
              Limpar tudo
            </button>
          </header>
          {opcoes.isLoading ? (
            <p className="p-4 text-sm text-stone-400">Carregando jogos…</p>
          ) : jogos.length === 0 ? (
            <p className="p-4 text-sm text-stone-500">Nenhum jogo a disputar neste campeonato.</p>
          ) : (
            <ul className="max-h-96 divide-y divide-stone-100 overflow-y-auto">
              {jogos.map((f) => {
                const par = placares[f.id];
                return (
                  <li key={f.id} className="flex flex-wrap items-center gap-3 px-4 py-2 text-sm">
                    <span className="w-24 shrink-0 text-[11px] text-stone-400">{formatarData(f.date)}</span>
                    <span className="min-w-48 flex-1 truncate">{f.home_team_name} <span className="text-stone-400">×</span> {f.away_team_name}</span>
                    <span className="flex gap-1">
                      {ATALHOS.map((a) => (
                        <button
                          key={a.nome}
                          type="button"
                          onClick={() => definir(f.id, a.placar)}
                          className={`border px-2 py-1 text-[11px] font-semibold transition-colors ${par && par[0] === a.placar[0] && par[1] === a.placar[1] ? "border-stone-900 bg-stone-900 text-paper" : "border-stone-300 text-stone-600 hover:border-stone-700"}`}
                        >
                          {a.nome}
                        </button>
                      ))}
                    </span>
                    <span className="flex items-center gap-1">
                      {[0, 1].map((lado) => (
                        <input
                          key={lado}
                          type="number"
                          min="0"
                          max="30"
                          placeholder="–"
                          className={`${controle} !w-14 text-center`}
                          aria-label={`${lado === 0 ? f.home_team_name : f.away_team_name}: gols simulados`}
                          value={par?.[lado] ?? ""}
                          onChange={(e) => {
                            const novo: Placar = [par?.[0] ?? "", par?.[1] ?? ""];
                            novo[lado] = e.target.value;
                            definir(f.id, novo[0] === "" && novo[1] === "" ? null : novo);
                          }}
                        />
                      ))}
                    </span>
                  </li>
                );
              })}
            </ul>
          )}
        </section>
      )}

      <button className={botaoPrimario} disabled={!liga || busy || !permitido} onClick={calcular}>
        {busy ? "Calculando…" : "Calcular cenário"}
      </button>
      {!permitido && <p className="mt-2 text-xs text-stone-500">Os cenários não estão disponíveis no seu plano.</p>}
      {definidos === 0 && liga && <button className={`${botao} ml-2`} disabled={busy || !permitido} onClick={calcular}>Ver sem placares hipotéticos</button>}

      {previsao && (!previsao.available ? (
        <Vazio titulo="Cenário indisponível">{previsao.reason}</Vazio>
      ) : (
        <section className="mt-6 overflow-x-auto">
          <p className="mb-3 text-xs text-stone-500">Cenário hipotético · probabilidades estimadas, sem garantia.</p>
          <table className="w-full text-sm">
            <thead className="text-[10px] tracking-wider text-stone-500 uppercase">
              <tr className="border-b border-stone-300">
                <th className="px-2 py-2 text-left">#</th>
                <th className="px-2 py-2 text-left">Time</th>
                <th className="px-2 py-2">J</th>
                <th className="px-2 py-2">Pts</th>
                {previsao.columns?.map((c) => <th className="px-3 py-2" key={c.id}>{c.label}</th>)}
              </tr>
            </thead>
            <tbody>
              {previsao.table?.map((row) => {
                const equipe = previsao.teams?.find((t) => String(t.team_id) === String(row.team_id));
                return (
                  <tr key={row.team_id} className="border-b border-stone-100">
                    <td className="px-2 py-1.5 text-stone-400">{row.position}</td>
                    <td className="px-2 py-1.5 font-semibold">{row.team_name ?? row.team_id}</td>
                    <td className="px-2 py-1.5 text-center">{row.played}</td>
                    <td className="px-2 py-1.5 text-center font-mono font-bold">{row.points}</td>
                    {previsao.columns?.map((c) => {
                      const valor = equipe?.probabilities[c.id];
                      return (
                        <td key={c.id} className="px-3 py-1.5 text-center font-mono text-xs" style={valor === undefined ? undefined : calor(valor)}>
                          {valor === undefined ? "—" : `${forecastPercent(valor, previsao, row.team_id, c.id)}%`}
                        </td>
                      );
                    })}
                  </tr>
                );
              })}
            </tbody>
          </table>
          {previsao.notes?.map((n) => <p key={n} className="mt-2 text-xs text-stone-500">{n}</p>)}
        </section>
      ))}
    </div>
  );
}
