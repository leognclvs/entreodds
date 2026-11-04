import { useQueryClient } from "@tanstack/react-query";
import { Bell, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";

import { api } from "@/lib/api";
import { nomeMetrica, useNotices, useRunner, useWatches, type Config } from "./shared";
import { Aviso, Campo, Segmentado, Vazio, botaoPrimario, controle } from "./ui";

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

  return (
    <div className="grid gap-8 lg:grid-cols-2">
      <section>
        <h2 className="font-serif text-xl font-semibold">Acompanhamentos</h2>
        <p className="mt-1 mb-4 text-sm text-stone-500">
          Receba um aviso quando o perfil jogar, tiver escalação publicada ou cruzar um limite. Métricas avisam quando a média dos últimos 20 jogos passa do valor definido.
        </p>
        {error && <Aviso tipo="erro">{error}</Aviso>}
        {message && <Aviso tipo="ok">{message}</Aviso>}

        {!perfil ? (
          <Vazio titulo="Nenhum perfil selecionado">
            Escolha um time ou jogador no Comparador para criar o acompanhamento.
            <div className="mt-3"><button className={botaoPrimario} onClick={irParaComparador}>Ir para o Comparador</button></div>
          </Vazio>
        ) : (
          <div className="space-y-4 border border-stone-200 p-4">
            <p className="text-sm">Perfil: <strong>{names[perfil] ?? "selecionado"}</strong></p>
            <Segmentado rotulo="Avisar quando" value={tipo} opcoes={TIPOS.map((t) => ({ id: t.id, nome: t.nome }))} onChange={setTipo} />
            {tipo === "metric" && (
              <div className="grid grid-cols-2 gap-3">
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
              <Bell size={14} /> Acompanhar
            </button>
          </div>
        )}

        <ul className="mt-5 divide-y divide-stone-200 border-t border-stone-200">
          {watches.data?.map((w) => (
            <li key={w.id} className="flex items-center justify-between gap-3 py-3 text-sm">
              <span>
                <strong>{names[w.team ?? w.player ?? ""] ?? "Perfil acompanhado"}</strong>
                <span className="block text-xs text-stone-500">
                  {w.kind === "metric" ? `${nomeMetrica(config.kind, w.metric_key)} · limite ${w.threshold}` : w.kind === "lineup" ? "Escalações" : "Resultados finais"}
                </span>
              </span>
              <button aria-label="Remover acompanhamento" className="text-stone-400 hover:text-red-600" onClick={() => run(async () => { await api.delete(`/studio/watches/${w.id}/`); await refresh(); })}>
                <Trash2 size={16} />
              </button>
            </li>
          ))}
        </ul>
        {!watches.data?.length && <p className="mt-3 text-sm text-stone-400">Nenhum acompanhamento ativo.</p>}
      </section>

      <section>
        <h2 className="font-serif text-xl font-semibold">Avisos</h2>
        {!notices.data?.length && <p className="mt-3 text-sm text-stone-500">Nenhum aviso novo.</p>}
        <ul className="mt-3 space-y-3">
          {notices.data?.map((n) => (
            <li key={n.id} className={`border p-4 ${n.read_at ? "border-stone-200 opacity-60" : "border-stone-900"}`}>
              <Link to={n.target} className="font-semibold hover:underline">{n.title}</Link>
              <p className="my-1 text-sm text-stone-600">{n.body}</p>
              {!n.read_at && (
                <button className="text-xs font-semibold underline" onClick={() => run(async () => { await api.post(`/studio/notices/${n.id}/read/`); await refresh(); })}>
                  Marcar como lido
                </button>
              )}
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
