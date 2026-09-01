import { useEffect, useState } from "react";

import { ColumnSelector } from "@/components/stats/ColumnSelector";
import { TeamLogo } from "@/components/ui/TeamLogo";
import { DEFAULT_STAT_KEYS, STAT_CATALOG } from "@/config/statCatalog";
import { useTeamLogoMap } from "@/hooks/useCatalog";
import type { TeamStanding } from "@/types/catalog";

const CHAVE_STORAGE = "eo:colunas-estatisticas-time";

function carregarColunasSalvas(): Set<string> {
  try {
    const bruto = localStorage.getItem(CHAVE_STORAGE);
    if (bruto) return new Set(JSON.parse(bruto) as string[]);
  } catch {
    // localStorage indisponível (aba privada, etc.) — cai para o padrão abaixo
  }
  return new Set(DEFAULT_STAT_KEYS);
}

/** Aba "Estatísticas": médias por jogo de cada time na competição, com colunas escolhidas pelo usuário (botão "Colunas") — reaproveita os campos já calculados em `TeamStanding` (todos MÉDIA por jogo, ver `apps.catalog.standings`). A escolha de colunas fica salva no navegador entre visitas. */
export function TeamStatsTable({ standings }: { standings: TeamStanding[] }) {
  const [colunas, setColunas] = useState<Set<string>>(carregarColunasSalvas);
  const logos = useTeamLogoMap();

  useEffect(() => {
    try {
      localStorage.setItem(CHAVE_STORAGE, JSON.stringify([...colunas]));
    } catch {
      // apenas uma conveniência — falha silenciosa se não puder persistir
    }
  }, [colunas]);

  const statsVisiveis = STAT_CATALOG.filter((s) => colunas.has(s.key));
  const ordenado = [...standings].sort((a, b) => b.xg - a.xg);

  return (
    <div>
      <div className="mb-3 flex justify-end">
        <ColumnSelector selected={colunas} onChange={setColunas} />
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
              <th className="sticky left-0 z-10 min-w-40 bg-paper py-2 pr-2 text-left after:absolute after:inset-y-0 after:-right-px after:w-px after:bg-stone-900 after:content-['']">
                Time
              </th>
              {statsVisiveis.map((stat) => (
                <th key={stat.key} className="w-20 px-1 py-2 text-center">
                  {stat.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {ordenado.map((linha) => (
              <tr key={linha.team_id ?? linha.team_name} className="group border-b border-stone-100 hover:bg-stone-50">
                <td className="sticky left-0 z-10 min-w-40 bg-paper py-2 pr-2 group-hover:bg-stone-50 after:absolute after:inset-y-0 after:-right-px after:w-px after:bg-stone-200 after:content-['']">
                  <span className="flex items-center gap-2 font-semibold text-stone-900">
                    <TeamLogo name={linha.team_name} logoUrl={logos.get(linha.team_name)} size={20} />
                    {linha.team_name}
                  </span>
                </td>
                {statsVisiveis.map((stat) => {
                  const valor = Number((linha as unknown as Record<string, number>)[stat.key] ?? 0);
                  return (
                    <td key={stat.key} className="px-1 py-2 text-center text-stone-600">
                      {valor.toFixed(stat.decimals ?? 1)}
                      {stat.suffix ?? ""}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
        {statsVisiveis.length === 0 && <p className="py-8 text-center text-stone-400">Nenhuma coluna selecionada — use o botão "Colunas" acima.</p>}
      </div>
      <p className="mt-2 text-xs text-stone-400">Todos os valores são a média por jogo na temporada selecionada.</p>
    </div>
  );
}
