import { useState } from "react";

import { api } from "@/lib/api";
import { useStudioOptions } from "@/hooks/useStudio";
import { forecastPercent, useRunner, type Forecast } from "./shared";
import { Aviso, ComoLer, Vazio, botao, botaoPrimario, controle } from "./ui";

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
  return { background: `color-mix(in srgb, #047857 ${Math.round(Math.min(1, p) * 40)}%, transparent)` };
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
    busy ? Promise.resolve() : run(async () => {
      const escolhidos = Object.fromEntries(
        Object.entries(placares).filter(([, par]) => par.every((v) => v !== "")).map(([id, par]) => [id, par.map(Number)]),
      );
      setPrevisao((await api.post("/studio/scenario/", { league: liga, scores: escolhidos })).data);
    });

  const margem = previsao?.simulations && previsao.simulations > 1 ? `±${((196 * 0.5) / Math.sqrt(previsao.simulations)).toFixed(1).replace(".", ",")}` : null;
  const link = "text-[13px] text-stone-700 underline hover:text-stone-900 disabled:opacity-40";
  const th = "border-b border-stone-900 px-2 py-1.5 text-[13px] font-semibold text-stone-600";
  const td = "h-8 border-b border-stone-200 px-2 whitespace-nowrap tabular-nums";

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <h2 className="text-base font-semibold">E se o jogo terminar assim?</h2>
        <select aria-label="Campeonato do cenário" className={`${controle} !w-72`} value={liga} onChange={(e) => { setLiga(e.target.value); setPlacares({}); setPrevisao(null); }}>
          <option value="">Selecione o campeonato e a temporada</option>
          {opcoes.data?.leagues.map((l) => <option key={l.slug} value={l.slug}>{l.name || l.slug}</option>)}
        </select>
        {liga && <span className="text-[13px] text-stone-600">{definidos} de {jogos.length} jogos com placar hipotético</span>}
        <span className="flex-1" />
        {liga && <button className={link} disabled={!definidos} onClick={() => setPlacares({})}>Limpar tudo</button>}
        {liga && definidos === 0 && <button className={botao} disabled={busy || !permitido} onClick={calcular}>Ver sem placares</button>}
        <button className={botaoPrimario} disabled={!liga || busy || !permitido} onClick={calcular}>{busy ? "Calculando… pode levar até 30 s na primeira vez" : "Calcular cenário"}</button>
      </div>
      <ComoLer>
        <p>Defina placares finais hipotéticos para alguns jogos. O cálculo aplica as regras cadastradas e simula os demais jogos, preservando os resultados oficiais.</p>
        <p>As chances são estimativas por simulação, sem garantia; 0% e 100% só aparecem quando comprovados.</p>
      </ComoLer>
      {error && <Aviso tipo="erro">{error}</Aviso>}
      {!permitido && <p className="text-[13px] text-stone-600">Os cenários não estão disponíveis no seu plano.</p>}

      {liga && (
        opcoes.isLoading ? (
          <p className="text-sm text-stone-600">Carregando jogos…</p>
        ) : jogos.length === 0 ? (
          <p className="text-sm text-stone-600">Nenhum jogo a disputar neste campeonato.</p>
        ) : (
          <div className="max-h-[420px] overflow-y-auto border-y border-stone-300" data-bloco="lista">
            <table className="w-full text-sm">
              <tbody>
                {jogos.map((f) => {
                  const par = placares[f.id];
                  return (
                    <tr key={f.id}>
                      <td className={`${td} w-28 text-[13px] text-stone-600`}>{formatarData(f.date)}</td>
                      <td className={`${td} w-full`}>{f.home_team_name} <span className="text-stone-600">×</span> {f.away_team_name}</td>
                      <td className={td}>
                        <span className="inline-flex h-7 border border-stone-300">
                          {ATALHOS.map((a) => (
                            <button
                              key={a.nome}
                              type="button"
                              onClick={() => definir(f.id, a.placar)}
                              className={`border-r border-stone-300 px-2 text-[13px] font-semibold last:border-r-0 ${par && par[0] === a.placar[0] && par[1] === a.placar[1] ? "bg-stone-900 text-paper" : "text-stone-600 hover:bg-stone-100"}`}
                            >
                              {a.nome}
                            </button>
                          ))}
                        </span>
                      </td>
                      <td className={td}>
                        <span className="inline-flex items-center gap-1">
                          {[0, 1].map((lado) => (
                            <input
                              key={lado}
                              type="number"
                              min="0"
                              max="30"
                              placeholder="–"
                              className={`${controle} !w-11 text-center`}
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
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )
      )}

      {previsao && (!previsao.available ? (
        <Vazio titulo="Cenário indisponível">{previsao.reason}</Vazio>
      ) : (
        <section className="space-y-1 pt-2" data-bloco="tabela">
          <h2 className="text-base font-semibold">Chances por time</h2>
          <p className="text-[13px] text-stone-600">
            Cenário hipotético · probabilidades estimadas, sem garantia
            {previsao.simulations && previsao.simulations > 1 ? ` · ${previsao.simulations.toLocaleString("pt-BR")} simulações` : ""}
            {margem ? ` · margem de erro de até ${margem} p.p. perto de 50%, menor nas pontas` : ""}
          </p>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr>
                  <th className={`${th} text-left`}>#</th>
                  <th className={`${th} text-left`}>Time</th>
                  <th className={`${th} text-right`}>J</th>
                  <th className={`${th} text-right`}>Pts</th>
                  {previsao.columns?.map((c) => <th className={`${th} text-right`} key={c.id}>{c.label}</th>)}
                </tr>
              </thead>
              <tbody>
                {previsao.table?.map((row) => {
                  const equipe = previsao.teams?.find((t) => String(t.team_id) === String(row.team_id));
                  return (
                    <tr key={row.team_id}>
                      <td className={`${td} text-stone-600`}>{row.position}</td>
                      <td className={`${td} font-semibold`}>{row.team_name ?? row.team_id}</td>
                      <td className={`${td} text-right`}>{row.played}</td>
                      <td className={`${td} text-right font-semibold`}>{row.points}</td>
                      {previsao.columns?.map((c) => {
                        const valor = equipe?.probabilities[c.id];
                        return (
                          <td key={c.id} className={`${td} text-right`} style={valor === undefined ? undefined : calor(valor)}>
                            {valor === undefined ? "—" : `${forecastPercent(valor, previsao, row.team_id, c.id)}%`}
                          </td>
                        );
                      })}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {previsao.notes && previsao.notes.length > 0 && (
            <ComoLer titulo="Como ler as chances">
              {previsao.notes.map((n) => <p key={n}>{n}</p>)}
            </ComoLer>
          )}
        </section>
      ))}
    </div>
  );
}
