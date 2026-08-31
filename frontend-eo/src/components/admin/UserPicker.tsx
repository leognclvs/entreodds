import { Search, X } from "lucide-react";
import { useState } from "react";

import { useSearchProfiles } from "@/hooks/useProfile";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";

/** Campo de busca de usuário por username/nome (`?search=` em `ProfileViewSet`), com resultado em dropdown — usado nas ferramentas admin que precisam de um usuário específico (ajuste de Tackle, prêmio manual de ranking) sem staff ter que digitar UUID de cabeça. */
export function UserPicker({
  label = "Usuário",
  selectedUserId,
  selectedLabel,
  onSelect,
}: {
  label?: string;
  selectedUserId: string | null;
  selectedLabel: string | null;
  onSelect: (userId: string | null, label: string | null) => void;
}) {
  const [busca, setBusca] = useState("");
  const { data: resultados, isFetching } = useSearchProfiles(busca);

  if (selectedUserId) {
    return (
      <div>
        <label className={classeLabel}>{label}</label>
        <div className="flex items-center justify-between border border-stone-300 bg-stone-50 px-3 py-2 text-sm">
          <span className="font-semibold text-stone-900">{selectedLabel}</span>
          <button type="button" onClick={() => onSelect(null, null)} className="text-stone-400 hover:text-red-600">
            <X className="h-4 w-4" />
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="relative">
      <label className={classeLabel}>{label}</label>
      <div className="relative">
        <Search className="pointer-events-none absolute top-1/2 left-3 h-3.5 w-3.5 -translate-y-1/2 text-stone-400" />
        <input
          className={`${classeInput} pl-9`}
          placeholder="Buscar por username ou nome..."
          value={busca}
          onChange={(e) => setBusca(e.target.value)}
        />
      </div>
      {busca.trim().length >= 2 && (
        <div className="absolute z-10 mt-1 w-full border border-stone-300 bg-paper shadow-lg">
          {isFetching ? (
            <p className="p-3 text-xs text-stone-400">Buscando...</p>
          ) : !resultados || resultados.length === 0 ? (
            <p className="p-3 text-xs text-stone-400">Nenhum usuário encontrado.</p>
          ) : (
            resultados.map((p) => (
              <button
                key={p.user}
                type="button"
                onClick={() => {
                  onSelect(p.user, `${p.username} (${p.email})`);
                  setBusca("");
                }}
                className="block w-full px-3 py-2 text-left text-sm hover:bg-stone-50"
              >
                <span className="font-semibold text-stone-900">{p.username}</span>{" "}
                <span className="text-xs text-stone-400">{p.email}</span>
              </button>
            ))
          )}
        </div>
      )}
    </div>
  );
}
