import { useQueryClient } from "@tanstack/react-query";
import { Bell, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";

import { api } from "@/lib/api";
import { nomeMetrica, useNotices, useRunner, useWatches, type Config } from "./shared";
import { Aviso, Campo, ComoLer, Segmentado, Vazio, botaoPrimario, controle } from "./ui";

interface Props {
  config: Config;
  names: Record<string, string>;
  owner: unknown;
  permitido: boolean;
  irParaComparador: () => void;
}

const TIPOS = [
  { id: "finished", nome: "Resultado final" },
  { id: "lineup", nome: "Escalação" },
  { id: "metric", nome: "Métrica" },
] as const;

export function Alertas({ config, names, owner, permitido, irParaComparador }: Props) {
  const client = useQueryClient();
  const { busy, error, message, setMessage, run } = useRunner();
  const watches = useWatches(owner, permitido);
  const notices = useNotices(owner, permitido);
  const [tipo, setTipo] = useState<"finished" | "lineup" | "metric">("finished");
  const [limite, setLimite] = useState("1");
  const [direcao, setDirecao] = useState<"above" | "below">("above");
  const perfil = config.kind === "competitions" ? undefined : config.entities[0];
  const scope = perfil ? config.entity_scopes?.[perfil] : undefined;
  const refresh = () => client.invalidateQueries({ queryKey: ["studio-owned", owner] });

  const th = "border-b border-stone-900 px-2 py-1.5 text-left text-[13px] font-semibold text-stone-600";
  const td = "h-8 border-b border-stone-200 px-2";

  return (
    <div className="grid gap-x-8 gap-y-4 lg:grid-cols-2" data-bloco="alertas">
      <section className="space-y-2">
        <h2 className="text-base font-semibold">Acompanhamentos</h2>
        <ComoLer>
          <p>Receba um aviso quando o perfil jogar, tiver escalação publicada ou cruzar um limite. Métricas avisam quando a média dos últimos 20 jogos passa do valor definido.</p>
        </ComoLer>
        {error && <Aviso tipo="erro">{error}</Aviso>}
        {message && <Aviso tipo="ok">{message}</Aviso>}

        {!perfil ? (
          <Vazio titulo="Nenhum perfil selecionado">
            Escolha um time ou jogador no Comparador para criar o acompanhamento.
            <div className="mt-2"><button className={botaoPrimario} onClick={irParaComparador}>Ir para o Comparador</button></div>
          </Vazio>
        ) : (
          <div className="space-y-2 border-y border-stone-200 py-2">
            <p className="text-sm">Perfil: <strong>{names[perfil] ?? "selecionado"}</strong></p>
            <Segmentado rotulo="Avisar quando" value={tipo} opcoes={TIPOS.map((t) => ({ id: t.id, nome: t.nome }))} onChange={setTipo} />
            {tipo === "metric" && (
              <div className="grid grid-cols-2 gap-2">
                <Segmentado rotulo={nomeMetrica(config.kind, config.metric)} value={direcao} opcoes={[{ id: "above", nome: "Pelo menos" }, { id: "below", nome: "No máximo" }]} onChange={setDirecao} />
                <Campo rotulo="Limite"><input className={controle} aria-label="Limite da métrica" type="number" step="any" value={limite} onChange={(e) => setLimite(e.target.value)} /></Campo>
              </div>
            )}
            <button
              className={botaoPrimario}
              disabled={busy || !permitido}
              onClick={() => run(async () => {
                await api.post("/studio/watches/", {
                  kind: tipo,
                  [config.kind === "teams" ? "team" : "player"]: perfil,
                  competition: scope ? scope.competition : config.competition ?? null,
                  season: scope ? scope.season : config.season ?? null,
                  metric_key: config.metric,
                  threshold: tipo === "metric" ? +limite : null,
                  direction: direcao,
                  min_samples: 3,
                });
                await refresh();
                setMessage("Acompanhamento criado.");
              })}
            >
              <Bell size={13} /> Acompanhar
            </button>
          </div>
        )}

        {watches.data?.length ? (
          <table className="w-full text-sm">
            <thead>
              <tr><th className={th}>Perfil</th><th className={th}>Aviso</th><th className={th}><span className="sr-only">Remover</span></th></tr>
            </thead>
            <tbody>
              {watches.data.map((w) => (
                <tr key={w.id}>
                  <td className={`${td} font-semibold`}>{names[w.team ?? w.player ?? ""] ?? "Perfil acompanhado"}</td>
                  <td className={td}>{w.kind === "metric" ? `${nomeMetrica(config.kind, w.metric_key)} · limite ${w.threshold}` : w.kind === "lineup" ? "Escalações" : "Resultados finais"}</td>
                  <td className={`${td} text-right`}>
                    <button aria-label="Remover acompanhamento" title="Remover" className="inline-flex h-7 w-7 items-center justify-center text-stone-700 hover:text-red-700" onClick={() => run(async () => { await api.delete(`/studio/watches/${w.id}/`); await refresh(); })}>
                      <Trash2 size={15} />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <p className="text-sm text-stone-600">Nenhum acompanhamento ativo.</p>
        )}
      </section>

      <section className="space-y-2">
        <h2 className="text-base font-semibold">Avisos</h2>
        {!notices.data?.length ? (
          <p className="text-sm text-stone-600">Nenhum aviso novo.</p>
        ) : (
          <ul className="border-t border-stone-200">
            {notices.data.map((n) => (
              <li key={n.id} className={`border-b border-stone-200 py-1.5 ${n.read_at ? "text-stone-600" : ""}`}>
                <p className="text-sm">
                  {!n.read_at && <span aria-label="Não lido" title="Não lido" className="mr-1">●</span>}
                  <Link to={n.target} className={`hover:underline ${n.read_at ? "" : "font-semibold"}`}>{n.title}</Link>
                </p>
                <p className="text-[13px] text-stone-600">{n.body}</p>
                {!n.read_at && (
                  <button className="text-[13px] text-stone-700 underline hover:text-stone-900" onClick={() => run(async () => { await api.post(`/studio/notices/${n.id}/read/`); await refresh(); })}>
                    Marcar como lido
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
