import { clsx } from "clsx";
import { useState } from "react";

import { ConfiguracaoTab } from "@/pages/admin/ranking/ConfiguracaoTab";
import { PremiarTab } from "@/pages/admin/ranking/PremiarTab";
import { legacyGamesEnabled } from "@/config/productFeatures";

type Aba = "premiar" | "configuracao";

const ABAS: { id: Aba; label: string }[] = [
  { id: "premiar", label: "Premiar" },
  { id: "configuracao", label: "Configuração" },
];

/**
 * Ranking — concessão manual de prêmios em Tackle (`GrantRankingRewardsView`,
 * novo) e configuração dos pesos/limiares da fórmula de reputação (movidos
 * de constantes fixas no código pra `SiteConfig.config`, editável aqui). A
 * VISUALIZAÇÃO do ranking em si já existe pro público em `/comunidade`
 * (aba Ranking) — não duplicada aqui, exceto pela prévia de quem seria
 * premiado (aba "Premiar").
 */
export default function AdminRanking() {
  const [aba, setAba] = useState<Aba>(legacyGamesEnabled ? "premiar" : "configuracao");

  return (
    <div>
      <div className="mb-6">
        <h2 className="font-serif text-2xl font-bold text-stone-900">Ranking</h2>
        <p className="text-sm text-stone-500">Configuração da reputação e das categorias da comunidade.</p>
      </div>

      <div className="mb-6 flex gap-1 border-b border-stone-200">
        {ABAS.filter(item => legacyGamesEnabled || item.id !== "premiar").map((item) => (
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

      {legacyGamesEnabled && aba === "premiar" && <PremiarTab />}
      {aba === "configuracao" && <ConfiguracaoTab />}
    </div>
  );
}
