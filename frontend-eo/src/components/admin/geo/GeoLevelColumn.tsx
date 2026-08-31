import { Plus } from "lucide-react";
import { useState } from "react";

import { LoadingState } from "@/components/ui/LoadingState";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";
import type { GeoStatus } from "@/types/geo";

interface ItemBase {
  id: string;
  nome: string;
  codigo: string | null;
  status: GeoStatus;
}

/**
 * UMA coluna da cascata País→Estado→Regional→Cidade→Bairro do painel admin
 * de Geografia — mostra TODO o que já existe nesse nível (não só `ativo`,
 * diferente dos seletores públicos) com um formulário de criação sempre à
 * vista logo abaixo, pra staff nunca criar um nó sem antes ver o que já
 * tem cadastrado (o pedido original era exatamente evitar duplicata/bagunça
 * na hierarquia geográfica).
 */
export function GeoLevelColumn<T extends ItemBase>({
  titulo,
  items,
  isLoading,
  selectedId,
  onSelect,
  onCreate,
  criando,
  desabilitado,
  placeholderDesabilitado,
}: {
  titulo: string;
  items: T[] | undefined;
  isLoading: boolean;
  selectedId: string | undefined;
  onSelect: (id: string) => void;
  onCreate: (nome: string, codigo: string) => void;
  criando: boolean;
  desabilitado?: boolean;
  placeholderDesabilitado?: string;
}) {
  const [novoNome, setNovoNome] = useState("");
  const [novoCodigo, setNovoCodigo] = useState("");

  function handleCriar(event: React.FormEvent) {
    event.preventDefault();
    if (!novoNome.trim()) return;
    onCreate(novoNome.trim(), novoCodigo.trim());
    setNovoNome("");
    setNovoCodigo("");
  }

  if (desabilitado) {
    return (
      <div className="min-w-48 flex-1">
        <p className="mb-2 text-[10px] font-bold tracking-wider text-stone-300 uppercase">{titulo}</p>
        <p className="text-xs text-stone-300 italic">{placeholderDesabilitado ?? "Selecione o nível anterior primeiro"}</p>
      </div>
    );
  }

  return (
    <div className="min-w-48 flex-1 border-l border-stone-100 pl-4 first:border-l-0 first:pl-0">
      <p className="mb-2 text-[10px] font-bold tracking-wider text-stone-500 uppercase">{titulo}</p>

      {isLoading ? (
        <LoadingState label="" />
      ) : (
        <div className="mb-3 max-h-56 space-y-0.5 overflow-y-auto">
          {(items ?? []).length === 0 && <p className="text-xs text-stone-400 italic">Nenhum cadastrado ainda.</p>}
          {(items ?? []).map((item) => (
            <button
              key={item.id}
              onClick={() => onSelect(item.id)}
              className={`block w-full truncate px-2 py-1.5 text-left text-xs font-semibold ${
                selectedId === item.id ? "bg-stone-900 text-paper" : item.status === "inativo" ? "text-stone-300 hover:bg-stone-50" : "text-stone-700 hover:bg-stone-50"
              }`}
              title={item.status === "inativo" ? "Inativo" : undefined}
            >
              {item.nome}
              {item.codigo ? ` (${item.codigo})` : ""}
              {item.status === "inativo" && " · inativo"}
            </button>
          ))}
        </div>
      )}

      <form onSubmit={handleCriar} className="space-y-1.5 border-t border-stone-100 pt-2">
        <label className={classeLabel}>Novo</label>
        <input placeholder="Nome" className={`${classeInput} text-xs`} value={novoNome} onChange={(e) => setNovoNome(e.target.value)} />
        <input placeholder="Código (opcional)" className={`${classeInput} text-xs`} value={novoCodigo} onChange={(e) => setNovoCodigo(e.target.value)} />
        <button
          type="submit"
          disabled={criando || !novoNome.trim()}
          className="flex w-full items-center justify-center gap-1 bg-stone-100 py-1.5 text-[11px] font-bold text-stone-700 uppercase hover:bg-stone-200 disabled:opacity-50"
        >
          <Plus className="h-3 w-3" /> {criando ? "Criando..." : "Adicionar"}
        </button>
      </form>
    </div>
  );
}
