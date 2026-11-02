import { useState } from "react";
import type { SofaMatchBundle } from "@/hooks/useSofascore";

const GROUPS: Record<string, string> = { "Match overview": "Resumo do jogo", "Shots": "Finalizações", "Attack": "Ataque", "Passes": "Passes", "Duels": "Duelos", "Defending": "Defesa", "Goalkeeping": "Goleiros", "Expected": "Estatísticas esperadas" };
const PERIODS: Record<string, string> = { ALL: "Jogo completo", "1ST": "1º tempo", "2ND": "2º tempo" };

export function MatchFullStatistics({ periods, home, away }: { periods: NonNullable<SofaMatchBundle["statistics_periods"]>; home: string; away: string }) {
  const [selected, setSelected] = useState("ALL");
  const current = periods.find(p => p.period === selected) ?? periods[0];
  if (!current) return null;
  return <section>
    <div className="mb-6 flex flex-wrap justify-center gap-2">{periods.map(p => <button key={p.period} onClick={() => setSelected(p.period)} className={`border px-4 py-2 text-xs font-semibold ${current.period === p.period ? "border-stone-900 bg-stone-900 text-white" : "border-stone-200 text-stone-500"}`}>{PERIODS[p.period] ?? p.period}</button>)}</div>
    <div className="mb-4 grid grid-cols-[minmax(0,1fr)_minmax(6rem,32%)_minmax(0,1fr)] text-center text-xs font-bold uppercase"><span className="text-stone-900">{home}</span><span /><span className="text-emerald-600">{away}</span></div>
    {current.groups.map((group, index) => <section key={`${group.name}-${index}`} className="mb-7"><h3 className="mb-2 border-b border-stone-200 pb-2 text-center text-[11px] font-semibold uppercase tracking-widest text-stone-500">{GROUPS[group.name] ?? group.name}</h3>{group.items.map((item, i) => {
      const max = Math.max(Math.abs(item.home_value ?? 0), Math.abs(item.away_value ?? 0), 0.001);
      return <div key={`${item.key}-${i}`} className="grid grid-cols-[minmax(0,1fr)_minmax(6rem,32%)_minmax(0,1fr)] items-center gap-2 border-b border-stone-100 py-3">
        <div className="flex min-w-0 items-center gap-2"><strong className="w-10 shrink-0 text-left font-mono text-xs text-stone-900">{item.home ?? "—"}</strong><div className="flex flex-1 justify-end"><span className="h-1 bg-stone-900" style={{ width: `${Math.abs(item.home_value ?? 0) / max * 100}%` }} /></div></div>
        <span className="text-center text-[10px] leading-tight text-stone-500 sm:text-xs">{item.label}</span>
        <div className="flex min-w-0 items-center gap-2"><div className="flex flex-1"><span className="h-1 bg-emerald-600" style={{ width: `${Math.abs(item.away_value ?? 0) / max * 100}%` }} /></div><strong className="w-10 shrink-0 text-right font-mono text-xs text-stone-900">{item.away ?? "—"}</strong></div>
      </div>;
    })}</section>)}
  </section>;
}
