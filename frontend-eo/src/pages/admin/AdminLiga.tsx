import { clsx } from "clsx";
import { useState } from "react";

import { BotsTab } from "@/pages/admin/liga/BotsTab";
import { DivisoesTab } from "@/pages/admin/liga/DivisoesTab";
import { GeografiaTab } from "@/pages/admin/liga/GeografiaTab";
import { LigasTab } from "@/pages/admin/liga/LigasTab";
import { TemporadasTab } from "@/pages/admin/liga/TemporadasTab";
import { HonorLeague } from '@/pages/comunidade/HonorLeague';

type Aba = "rodadas" | "temporadas" | "divisoes" | "ligas" | "bots" | "geografia";

const ABAS: { id: Aba; label: string }[] = [
  {id: 'rodadas', label: 'Rodadas gratuitas'},
  { id: "temporadas", label: "Temporadas" },
  { id: "divisoes", label: "Divisões" },
  { id: "ligas", label: "Ligas" },
  { id: "bots", label: "Bots" },
  { id: "geografia", label: "Geografia" },
];

/**
 * Liga — operação das temporadas (formar grupos/processar fim), config de
 * divisões (grupos/vagas de promoção-rebaixamento/critério de desempate/
 * recompensas + config global), bots pra preencher grupos vazios, e criação
 * controlada da hierarquia geográfica.
 */
export default function AdminLiga() {
  const [aba, setAba] = useState<Aba>("rodadas");

  return (
    <div>
      <div className="mb-6">
        <h2 className="font-serif text-2xl font-bold text-stone-900">Liga</h2>
        <p className="text-sm text-stone-500">Temporadas, classificações, ligas, bots e hierarquia geográfica.</p>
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

      {aba === "temporadas" && <TemporadasTab />}
      {aba === 'rodadas' && <HonorLeague admin />}
      {aba === "divisoes" && <DivisoesTab />}
      {aba === "ligas" && <LigasTab />}
      {aba === "bots" && <BotsTab />}
      {aba === "geografia" && <GeografiaTab />}
    </div>
  );
}
