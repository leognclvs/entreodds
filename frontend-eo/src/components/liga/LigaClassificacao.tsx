import { Link } from "react-router-dom";

import type { LigaDivisaoConfig, LigaGrupoMembro } from "@/types/liga";

interface Zona {
  label: string;
  borderColor: string;
  linhas: LigaGrupoMembro[];
}

/**
 * Classificação de um grupo, agrupada por zona (promoção / manutenção /
 * rebaixamento) — mesma linguagem visual de tabela de classificação de
 * futebol: uma barra vertical colorida "em colchete" à esquerda de cada
 * zona.
 */
export function LigaClassificacao({
  linhas,
  config,
  meuUserId,
}: {
  linhas: LigaGrupoMembro[];
  config: Pick<LigaDivisaoConfig, "vagas_promocao" | "vagas_rebaixamento" | "rebaixa_para_origem">;
  meuUserId?: string;
}) {
  const total = linhas.length;
  const promocaoN = Math.min(config.vagas_promocao, total);
  const rebaixamentoN = Math.min(config.vagas_rebaixamento, Math.max(total - promocaoN, 0));
  const meioN = total - promocaoN - rebaixamentoN;

  const zonas: Zona[] = [];
  if (promocaoN > 0) zonas.push({ label: "Promoção", borderColor: "border-emerald-500", linhas: linhas.slice(0, promocaoN) });
  if (meioN > 0) zonas.push({ label: "", borderColor: "border-stone-200", linhas: linhas.slice(promocaoN, promocaoN + meioN) });
  if (rebaixamentoN > 0) {
    zonas.push({
      label: config.rebaixa_para_origem ? "Rebaixamento — volta ao bairro de origem" : "Rebaixamento",
      borderColor: "border-red-500",
      linhas: linhas.slice(promocaoN + meioN),
    });
  }

  if (total === 0) {
    return <p className="py-8 text-center text-sm text-stone-400">Nenhum participante nesse grupo ainda.</p>;
  }

  return (
    <div className="space-y-4">
      {zonas.map((zona, zi) => (
        <div key={zi}>
          {zona.label && <div className="mb-1.5 text-[11px] font-bold tracking-wide text-stone-500 uppercase">{zona.label}</div>}
          <div className={`border-l-2 ${zona.borderColor}`}>
            {zona.linhas.map((row) => (
              <div
                key={row.id}
                className={`flex items-center gap-3 border-b border-stone-100 px-3 py-2 last:border-0 ${row.user === meuUserId ? "bg-blue-50" : ""}`}
              >
                <span className="w-5 text-right text-xs font-bold text-stone-400">{row.posicao ?? "—"}</span>
                <Link to={`/perfil/${row.username}`} className="flex-1 truncate text-sm font-medium text-stone-800 hover:underline">
                  {row.username}
                </Link>
                <span className="hidden text-xs tabular-nums text-stone-400 sm:inline">
                  {row.vitorias}V {row.derrotas}D
                </span>
                <span className="w-10 text-right text-sm font-bold tabular-nums text-stone-700">{Number(row.pontos).toFixed(0)}</span>
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
