import { useQueryClient } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";

import { api } from "@/lib/api";
import { nomeMetrica, useRunner, useSaved, type Config } from "./shared";
import { Aviso, ComoLer, Vazio, botao } from "./ui";

const th = "border-b border-stone-900 px-2 py-1.5 text-left text-[13px] font-semibold text-stone-600";
const td = "h-8 border-b border-stone-200 px-2 whitespace-nowrap";
const TIPO = { competitions: "Campeonatos", teams: "Times", players: "Jogadores" } as const;

export function Paineis({ owner, permitido, abrir }: { owner: unknown; permitido: boolean; abrir: (config: Config) => void }) {
  const client = useQueryClient();
  const saved = useSaved(owner, permitido);
  const { busy, error, run } = useRunner();

  if (!permitido) return <Vazio titulo="Painéis não disponíveis no seu plano" />;
  return (
    <div className="space-y-2" data-bloco="paineis">
      <div className="flex flex-wrap items-center gap-x-3">
        <h2 className="text-base font-semibold">Painéis salvos</h2>
        {!!saved.data?.length && <span className="text-[13px] text-stone-600">{saved.data.length} {saved.data.length === 1 ? "painel" : "painéis"}</span>}
      </div>
      <ComoLer>
        <p>Um painel guarda os perfis e os filtros de uma comparação. Monte a comparação no Comparador e use “Salvar”; aqui você abre ou exclui.</p>
      </ComoLer>
      {error && <Aviso tipo="erro">{error}</Aviso>}
      {!saved.data?.length ? (
        <Vazio titulo="Nenhum painel salvo">Monte uma comparação no Comparador e use “Salvar” para guardar perfis e filtros aqui.</Vazio>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr>
                <th className={th}>Painel</th>
                <th className={th}>Tipo</th>
                <th className={`${th} text-right`}>Perfis</th>
                <th className={th}>Jogos</th>
                <th className={th}>Métrica do gráfico</th>
                <th className={th}><span className="sr-only">Ações</span></th>
              </tr>
            </thead>
            <tbody>
              {saved.data.map((s) => (
                <tr key={s.id}>
                  <td className={`${td} font-semibold`}>{s.title}</td>
                  <td className={td}>{TIPO[s.config.kind as keyof typeof TIPO] ?? "Perfis"}</td>
                  <td className={`${td} text-right tabular-nums`}>{s.config.entities.length}</td>
                  <td className={td}>{s.config.last_matches === null ? "todos do recorte" : `últimos ${s.config.last_matches}`}</td>
                  <td className={td}>{nomeMetrica(s.config.kind, s.config.metric)}</td>
                  <td className={`${td} text-right`}>
                    <button className={botao} onClick={() => abrir(s.config)}>Abrir</button>
                    <button
                      aria-label={`Excluir ${s.title}`}
                      title="Excluir painel"
                      disabled={busy}
                      className="ml-1 inline-flex h-7 w-7 items-center justify-center text-stone-700 hover:text-red-700 disabled:opacity-40"
                      onClick={() => run(async () => { await api.delete(`/studio/studies/${s.id}/`); await client.invalidateQueries({ queryKey: ["studio-owned", owner] }); })}
                    >
                      <Trash2 size={15} />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
