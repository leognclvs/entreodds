import { STAT_CATALOG } from "@/config/statCatalog";
import type { MatchStatsComparison } from "@/types/catalog";

/**
 * Uma linha de estatística: valor/barra à esquerda (casa), rótulo fixo no
 * centro, barra/valor à direita (fora) — mesmo design editorial do resto do
 * site (`paper`/`stone`, sem cantos arredondados). Cada barra é ancorada
 * junto ao rótulo e cresce em direção à borda, proporcional ao MAIOR dos
 * dois valores da linha (não à soma).
 */
function LinhaEstatistica({
  label, valorCasa, valorFora, decimals, suffix,
}: {
  label: string; valorCasa: number; valorFora: number; decimals: number; suffix: string;
}) {
  const maior = Math.max(valorCasa, valorFora, 0.0001);
  const pctCasa = (valorCasa / maior) * 100;
  const pctFora = (valorFora / maior) * 100;

  return (
    <div className="grid grid-cols-[2.25rem_1fr_auto_1fr_2.25rem] items-center gap-1.5 py-1.5">
      <span className="text-right font-mono text-[11px] font-bold text-stone-900">
        {valorCasa.toFixed(decimals)}
        {suffix}
      </span>
      <div className="flex justify-end">
        <div className="h-[3px] bg-stone-900" style={{ width: `${pctCasa}%` }} />
      </div>
      <span className="px-1 text-center text-[9px] font-medium tracking-wide whitespace-nowrap text-stone-400 uppercase">{label}</span>
      <div className="flex justify-start">
        <div className="h-[3px] bg-emerald-600" style={{ width: `${pctFora}%` }} />
      </div>
      <span className="text-left font-mono text-[11px] font-bold text-stone-900">
        {valorFora.toFixed(decimals)}
        {suffix}
      </span>
    </div>
  );
}

/** Aba "Estatísticas" da página de partida: comparação casa x fora, na largura do container da página (mesma da barra de abas acima) — mesma linguagem visual do restante do site (não é um widget à parte). Mostra SEMPRE todas as estatísticas, sem filtro/seletor de colunas. */
export function MatchStatsPanel({ stats }: { stats: MatchStatsComparison }) {
  return (
    <div>
      <div className="mb-1 grid grid-cols-[2.25rem_1fr_auto_1fr_2.25rem] items-center gap-1.5">
        <span />
        <span className="truncate text-right text-[10px] font-bold tracking-wide text-stone-900 uppercase">{stats.home.team_name}</span>
        <span className="px-1" />
        <span className="truncate text-left text-[10px] font-bold tracking-wide text-emerald-700 uppercase">{stats.away.team_name}</span>
        <span />
      </div>

      <div className="divide-y divide-stone-100">
        {STAT_CATALOG.filter((stat) => !stats.available_metrics || stats.available_metrics.includes(stat.key)).map((stat) => (
          <LinhaEstatistica
            key={stat.key}
            label={stat.label}
            valorCasa={Number((stats.home as unknown as Record<string, number>)[stat.key] ?? 0)}
            valorFora={Number((stats.away as unknown as Record<string, number>)[stat.key] ?? 0)}
            decimals={stat.decimals ?? 1}
            suffix={stat.suffix ?? ""}
          />
        ))}
      </div>
    </div>
  );
}
