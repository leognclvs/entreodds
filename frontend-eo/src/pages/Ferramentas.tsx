import { clsx } from "clsx";
import { useState } from "react";

import { BetJournalTab } from "@/pages/ferramentas/BetJournalTab";
import { SavedArticlesTab } from "@/pages/ferramentas/SavedArticlesTab";
import { StrategySimulatorTab } from "@/pages/ferramentas/StrategySimulatorTab";

type Aba = "diario" | "simulador" | "salvos";

const ABAS: { id: Aba; label: string }[] = [
  { id: "diario", label: "Diário de Apostas" },
  { id: "simulador", label: "Simulador de Estratégias" },
  { id: "salvos", label: "Artigos Salvos" },
];

/** "Minhas Ferramentas" — reúne Diário de Apostas, Simulador de Estratégias e Artigos Salvos numa única entrada de menu (antes 3 itens separados), cada um em sua aba. */
export default function Ferramentas() {
  const [aba, setAba] = useState<Aba>("diario");

  return (
    <div className="mx-auto max-w-3xl">
      <div className="mb-6">
        <h2 className="font-serif text-2xl font-bold text-stone-900">Minhas Ferramentas</h2>
        <p className="text-sm text-stone-500">Diário de apostas, simulador de estratégias e artigos salvos.</p>
      </div>

      <div className="mb-6 flex flex-wrap gap-1 border-b border-stone-200">
        {ABAS.map((item) => (
          <button
            key={item.id}
            onClick={() => setAba(item.id)}
            className={clsx(
              "px-3 py-2 text-xs font-semibold uppercase",
              aba === item.id ? "border-b-2 border-stone-900 text-stone-900" : "text-stone-400 hover:text-stone-700",
            )}
          >
            {item.label}
          </button>
        ))}
      </div>

      {aba === "diario" && <BetJournalTab />}
      {aba === "simulador" && <StrategySimulatorTab />}
      {aba === "salvos" && <SavedArticlesTab />}
    </div>
  );
}
