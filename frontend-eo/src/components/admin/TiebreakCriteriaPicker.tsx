import { ChevronDown, ChevronUp, X } from "lucide-react";

import { TIEBREAK_CRITERIA, type TiebreakCriterion } from "@/types/catalogAdmin";

const LABEL: Record<TiebreakCriterion, string> = Object.fromEntries(TIEBREAK_CRITERIA.map((c) => [c.id, c.label])) as Record<TiebreakCriterion, string>;

/**
 * Editor de critérios de desempate, EM ORDEM (o primeiro que diferenciar
 * dois times decide — ver `apps.catalog.standings.sort_standings`). Usado
 * tanto para `format_config.tiebreak_criteria` (tabela geral) quanto
 * `best_thirds_tiebreakers` (melhores terceiros) — mesma forma
 * (`TiebreakCriterion[]`), rótulo do campo passado por fora.
 */
export function TiebreakCriteriaPicker({ value, onChange }: { value: TiebreakCriterion[]; onChange: (v: TiebreakCriterion[]) => void }) {
  const disponiveis = TIEBREAK_CRITERIA.filter((c) => !value.includes(c.id));

  function mover(index: number, direcao: -1 | 1) {
    const proximo = [...value];
    const alvo = index + direcao;
    if (alvo < 0 || alvo >= proximo.length) return;
    [proximo[index], proximo[alvo]] = [proximo[alvo], proximo[index]];
    onChange(proximo);
  }

  function remover(index: number) {
    onChange(value.filter((_, i) => i !== index));
  }

  return (
    <div className="space-y-2">
      {value.length === 0 ? (
        <p className="text-xs text-stone-400">Nenhum critério customizado — usa o padrão (pontos, confronto direto, saldo de gols).</p>
      ) : (
        <ol className="space-y-1">
          {value.map((criterio, i) => (
            <li key={criterio} className="flex items-center gap-2 border border-stone-200 bg-stone-50 px-2 py-1.5 text-xs">
              <span className="w-4 flex-shrink-0 text-center font-bold text-stone-400">{i + 1}</span>
              <span className="flex-1 text-stone-800">{LABEL[criterio]}</span>
              <button type="button" onClick={() => mover(i, -1)} disabled={i === 0} className="text-stone-400 hover:text-stone-900 disabled:opacity-30" title="Subir prioridade">
                <ChevronUp className="h-3.5 w-3.5" />
              </button>
              <button type="button" onClick={() => mover(i, 1)} disabled={i === value.length - 1} className="text-stone-400 hover:text-stone-900 disabled:opacity-30" title="Descer prioridade">
                <ChevronDown className="h-3.5 w-3.5" />
              </button>
              <button type="button" onClick={() => remover(i)} className="text-stone-400 hover:text-red-600" title="Remover">
                <X className="h-3.5 w-3.5" />
              </button>
            </li>
          ))}
        </ol>
      )}

      {disponiveis.length > 0 && (
        <select
          className="w-full border border-stone-300 bg-paper px-3 py-1.5 text-xs text-stone-500"
          value=""
          onChange={(e) => {
            if (e.target.value) onChange([...value, e.target.value as TiebreakCriterion]);
          }}
        >
          <option value="">+ Adicionar critério de desempate...</option>
          {disponiveis.map((c) => (
            <option key={c.id} value={c.id}>{c.label}</option>
          ))}
        </select>
      )}
    </div>
  );
}
