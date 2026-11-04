import { clsx } from "clsx";
import { useState } from "react";

import { BoloesTab } from "@/pages/comunidade/BoloesTab";
import { LigaTab } from "@/pages/comunidade/LigaTab";
import { legacyGamesEnabled } from "@/config/productFeatures";
import { RankingTab } from "@/pages/comunidade/RankingTab";

type Aba = "boloes" | "ranking" | "liga";

const ABAS: { id: Aba; label: string }[] = [
  { id: "boloes", label: "Bolões" },
  { id: "ranking", label: "Ranking" },
  { id: "liga", label: "Liga" },
];

/** "Comunidade" — reúne Bolões e Ranking numa única entrada de menu. */
export default function Comunidade() {
  const [aba, setAba] = useState<Aba>(legacyGamesEnabled ? "boloes" : "ranking");

  return (
    <div>
      <div className="mb-6">
        <h2 className="font-serif text-2xl font-bold text-stone-900">Comunidade</h2>
        <p className="text-sm text-stone-500">Comunidade, reputação e participação no EntreOdds.</p>
      </div>

      <div className="mb-6 flex gap-1 border-b border-stone-200">
        {ABAS.filter(item => legacyGamesEnabled || item.id !== "boloes").map((item) => (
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

      {legacyGamesEnabled && aba === "boloes" && <BoloesTab />}
      {aba === "ranking" && <RankingTab />}
      {aba === "liga" && <LigaTab />}
    </div>
  );
}
