import { clsx } from "clsx";
import { useState } from "react";

import { CompetitionsTab } from "@/pages/admin/catalog/CompetitionsTab";
import { MatchesTab } from "@/pages/admin/catalog/MatchesTab";
import { PlayersTab } from "@/pages/admin/catalog/PlayersTab";
import { RegrasTab } from "@/pages/admin/catalog/RegrasTab";
import { SeasonsTab } from "@/pages/admin/catalog/SeasonsTab";
import { TeamsTab } from "@/pages/admin/catalog/TeamsTab";
import { RelatedRecordsTab } from "@/pages/admin/catalog/RelatedRecordsTab";
import { LogosTab } from "@/pages/admin/catalog/LogosTab";

type Aba = "competicoes" | "times" | "jogadores" | "temporadas" | "regras" | "partidas" | "transferencias" | "vinculos" | "paises" | "escudos";

const ABAS: { id: Aba; label: string }[] = [
  { id: "competicoes", label: "Competições" },
  { id: "times", label: "Times" },
  { id: "jogadores", label: "Jogadores" },
  { id: "temporadas", label: "Temporadas" },
  { id: "regras", label: "Regras" },
  { id: "partidas", label: "Partidas" },
  { id: "transferencias", label: "Transferências" },
  { id: "vinculos", label: "Vínculos por temporada" },
  { id: "paises", label: "Países" },
  { id: "escudos", label: "Escudos" },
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
 * A aba "Partidas" (`MatchesTab.tsx`) lista as partidas de UMA
 * competição+temporada por vez (o total geral facilmente passa de uma
 * centena) e permite apagar tudo de uma vez — útil quando uma recoleta
 * inteira de uma competição/temporada é necessária. Criação/edição campo a
 * campo continua em "Coleta de Dados" (`AdminColeta.tsx`/
 * `AdminMatchForm.tsx`), inclusive o link de cada linha aqui.
 *
 * Deliberadamente FORA desta versão: as tabelas de junção N:N
 * (`CompetitionSeason`/`TeamSeason`/`PlayerSeason`) e transferências de
 * jogador — essas continuam só pelo Django Admin.
 */
export default function AdminCatalog() {
  const [aba, setAba] = useState<Aba>("competicoes");

  return (
    <div>
      <div className="mb-6">
        <h2 className="font-serif text-2xl font-bold text-stone-900">Catálogo Esportivo</h2>
        <p className="text-sm text-stone-500">Competições, times, jogadores, temporadas e partidas.</p>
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

      {aba === "competicoes" && <CompetitionsTab />}
      {aba === "times" && <TeamsTab />}
      {aba === "jogadores" && <PlayersTab />}
      {aba === "temporadas" && <SeasonsTab />}
      {aba === "regras" && <RegrasTab />}
      {aba === "partidas" && <MatchesTab />}
      {aba === "transferencias" && <RelatedRecordsTab />}
      {aba === "vinculos" && <RelatedRecordsTab memberships initial="team-seasons" />}
      {aba === "paises" && <RelatedRecordsTab initial="countries" />}
      {aba === "escudos" && <LogosTab />}
    </div>
  );
}
