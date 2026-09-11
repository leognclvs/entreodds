import { Check, Pencil, Plus, Trash2, X } from "lucide-react";
import { useState } from "react";

import { LoadingState } from "@/components/ui/LoadingState";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";
import type { GeoNodeFormInput, GeoStatus } from "@/types/geo";

interface ItemBase {
  id: string;
  nome: string;
  codigo: string | null;
  ordem: number;
  status: GeoStatus;
}

function EditarItem({ item, onSalvar, onCancelar, onApagar, salvando }: {
  item: ItemBase;
  onSalvar: (input: Partial<GeoNodeFormInput>) => void;
  onCancelar: () => void;
  onApagar: () => void;
  salvando: boolean;
}) {
  const [nome, setNome] = useState(item.nome);
  const [codigo, setCodigo] = useState(item.codigo ?? "");
  const [ordem, setOrdem] = useState(String(item.ordem));
  const [status, setStatus] = useState<GeoStatus>(item.status);

  function handleSalvar(e: React.FormEvent) {
    e.preventDefault();
    if (!nome.trim()) return;
    onSalvar({ nome: nome.trim(), codigo: codigo.trim() || undefined, ordem: Number(ordem) || 0, status });
  }

  return (
    <form onSubmit={handleSalvar} className="mb-1 space-y-1.5 border border-stone-300 bg-stone-50 p-2">
      <input className={`${classeInput} text-xs`} value={nome} onChange={(e) => setNome(e.target.value)} placeholder="Nome" autoFocus />
      <div className="flex gap-1.5">
        <input className={`${classeInput} text-xs`} value={codigo} onChange={(e) => setCodigo(e.target.value)} placeholder="Código" />
        <input
          type="number"
          className={`${classeInput} w-16 text-xs`}
          value={ordem}
          onChange={(e) => setOrdem(e.target.value)}
          title="Ordem de exibição"
        />
      </div>
      <select className={`${classeInput} text-xs`} value={status} onChange={(e) => setStatus(e.target.value as GeoStatus)}>
        <option value="ativo">Ativo</option>
        <option value="inativo">Inativo</option>
      </select>
      <div className="flex items-center gap-1.5 pt-0.5">
        <button
          type="submit"
          disabled={salvando || !nome.trim()}
          className="flex flex-1 items-center justify-center gap-1 bg-stone-900 py-1 text-[11px] font-bold text-paper uppercase hover:bg-stone-700 disabled:opacity-50"
        >
          <Check className="h-3 w-3" /> Salvar
        </button>
        <button type="button" onClick={onCancelar} className="p-1 text-stone-400 hover:text-stone-700" title="Cancelar">
          <X className="h-3.5 w-3.5" />
        </button>
        <button
          type="button"
          onClick={() => {
            if (window.confirm(`Apagar "${item.nome}"? Isso também apaga tudo abaixo dele na hierarquia.`)) onApagar();
          }}
          className="p-1 text-stone-400 hover:text-red-600"
          title="Apagar"
        >
          <Trash2 className="h-3.5 w-3.5" />
        </button>
      </div>
    </form>
  );
}

/**
 * UMA coluna da cascata País→Estado→Regional→Cidade→Bairro do painel admin
 * de Geografia — mostra TODO o que já existe nesse nível (não só `ativo`,
 * diferente dos seletores públicos), com criação, EDIÇÃO (nome/código/
 * ordem/status) e exclusão inline por item — o pedido original era
 * exatamente evitar duplicata/bagunça na hierarquia, então cada nível
 * sempre mostra o que já existe antes de deixar staff mexer em algo.
 */
export function GeoLevelColumn<T extends ItemBase>({
  titulo,
  items,
  isLoading,
  selectedId,
  onSelect,
  onCreate,
  criando,
  onUpdate,
  onDelete,
  salvando,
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
  onUpdate: (id: string, input: Partial<GeoNodeFormInput>) => void;
  onDelete: (id: string) => void;
  salvando: boolean;
  desabilitado?: boolean;
  placeholderDesabilitado?: string;
}) {
  const [novoNome, setNovoNome] = useState("");
  const [novoCodigo, setNovoCodigo] = useState("");
  const [editandoId, setEditandoId] = useState<string | null>(null);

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
        <div className="mb-3 max-h-72 space-y-0.5 overflow-y-auto">
          {(items ?? []).length === 0 && <p className="text-xs text-stone-400 italic">Nenhum cadastrado ainda.</p>}
          {(items ?? []).map((item) =>
            editandoId === item.id ? (
              <EditarItem
                key={item.id}
                item={item}
                salvando={salvando}
                onCancelar={() => setEditandoId(null)}
                onSalvar={(input) => {
                  onUpdate(item.id, input);
                  setEditandoId(null);
                }}
                onApagar={() => onDelete(item.id)}
              />
            ) : (
              <div key={item.id} className="group flex items-center">
                <button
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
                <button
                  onClick={() => setEditandoId(item.id)}
                  className={`shrink-0 p-1.5 opacity-0 group-hover:opacity-100 ${
                    selectedId === item.id ? "text-stone-400 hover:text-paper" : "text-stone-300 hover:text-stone-700"
                  }`}
                  title="Editar"
                >
                  <Pencil className="h-3 w-3" />
                </button>
              </div>
            ),
          )}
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
