import { useQueryClient } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";

import { api } from "@/lib/api";
import { nomeMetrica, useRunner, useSaved, type Config } from "./shared";
import { Aviso, Vazio, botao } from "./ui";

export function Paineis({ owner, permitido, abrir }: { owner: unknown; permitido: boolean; abrir: (config: Config) => void }) {
  const client = useQueryClient();
  const saved = useSaved(owner, permitido);
  const { busy, error, run } = useRunner();

  if (!permitido) return <Vazio titulo="Painéis não disponíveis no seu plano" />;
  return (
    <div>
      {error && <Aviso tipo="erro">{error}</Aviso>}
      {!saved.data?.length ? (
        <Vazio titulo="Nenhum painel salvo">Monte uma comparação no Comparador e use “Salvar” para guardar perfis e filtros aqui.</Vazio>
      ) : (
        <ul className="grid gap-4 md:grid-cols-2">
          {saved.data.map((s) => (
            <li key={s.id} className="flex flex-col justify-between gap-4 border border-stone-200 p-4">
              <div>
                <h2 className="font-serif text-lg font-semibold">{s.title}</h2>
                <p className="mt-1 text-xs text-stone-500">
                  {s.config.kind === "competitions" ? "Campeonatos" : s.config.kind === "teams" ? "Times" : "Jogadores"} · {s.config.entities.length} perfis · {s.config.last_matches === null ? "todos os jogos do recorte" : `últimos ${s.config.last_matches} jogos`} · {nomeMetrica(s.config.kind, s.config.metric)}
                </p>
              </div>
              <div className="flex items-center justify-between">
                <button className={botao} onClick={() => abrir(s.config)}>Abrir</button>
                <button
                  aria-label={`Excluir ${s.title}`}
                  disabled={busy}
                  className="text-stone-400 hover:text-red-600"
                  onClick={() => run(async () => { await api.delete(`/studio/studies/${s.id}/`); await client.invalidateQueries({ queryKey: ["studio-owned", owner] }); })}
                >
                  <Trash2 size={16} />
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
