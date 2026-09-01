import { clsx } from "clsx";
import { useState } from "react";

import { CompetitionsTab } from "@/pages/admin/catalog/CompetitionsTab";
import { PlayersTab } from "@/pages/admin/catalog/PlayersTab";
import { RegrasTab } from "@/pages/admin/catalog/RegrasTab";
import { SeasonsTab } from "@/pages/admin/catalog/SeasonsTab";
import { TeamsTab } from "@/pages/admin/catalog/TeamsTab";

type Aba = "competicoes" | "times" | "jogadores" | "temporadas" | "regras";

const ABAS: { id: Aba; label: string }[] = [
  { id: "competicoes", label: "Competições" },
  { id: "times", label: "Times" },
  { id: "jogadores", label: "Jogadores" },
  { id: "temporadas", label: "Temporadas" },
  { id: "regras", label: "Regras" },
];

/**
 * Catálogo Esportivo — CRUD de Competições/Times/Jogadores/Temporadas, cada
 * um em sua própria aba, com formulário em modal (mais rápido que navegar
 * pra uma página nova, já que os campos de cada entidade cabem
 * confortavelmente numa janela). A aba "Regras" (`RegrasTab.tsx`) cobre
 * `CompetitionRule`/`CompetitionChampion`/`StandingsAdjustment` — zonas de
 * classificação (vaga continental, rebaixamento, repescagens...), campeões
 * declarados e ajustes manuais de pontos — que antes só davam pra editar
 * pelo Django Admin (`/admin/`); os três ViewSets já eram staff-write
 * completos, só faltava a tela.
 *
 * Deliberadamente FORA desta primeira versão: Partidas (`Match` tem ~40
 * campos — estatísticas completas de posse/finalizações/xG/etc. — melhor
 * como sua própria tela, possivelmente integrada com "Coleta de Dados" já
 * que é de lá que a maioria desses números viria de verdade) e as tabelas
 * de junção N:N (`CompetitionSeason`/`TeamSeason`/`PlayerSeason`) e
 * transferências de jogador — essas continuam só pelo Django Admin.
 */
export default function AdminCatalog() {
  const [aba, setAba] = useState<Aba>("competicoes");

  return (
    <div>
      <div className="mb-6">
        <h2 className="font-serif text-2xl font-bold text-stone-900">Catálogo Esportivo</h2>
        <p className="text-sm text-stone-500">Competições, times, jogadores e temporadas.</p>
      </div>

      <div className="mb-6 flex gap-1 border-b border-stone-200">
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

      {aba === "competicoes" && <CompetitionsTab />}
      {aba === "times" && <TeamsTab />}
      {aba === "jogadores" && <PlayersTab />}
      {aba === "temporadas" && <SeasonsTab />}
      {aba === "regras" && <RegrasTab />}
    </div>
  );
}
