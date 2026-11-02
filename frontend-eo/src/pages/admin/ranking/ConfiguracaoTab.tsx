import { useEffect, useState } from "react";

import { LoadingState } from "@/components/ui/LoadingState";
import { useSiteConfig, useUpdateSiteConfig } from "@/hooks/useSiteConfig";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";
import type { ReputationThresholds, ReputationWeights } from "@/hooks/useSiteConfig";

const LABEL_PESO: Record<keyof ReputationWeights, string> = {
  roi: "ROI",
  odds: "Dificuldade dos palpites",
  consistency: "Consistência",
  tenure: "Tempo de casa",
  recent: "Desempenho recente (30d)",
};

const LABEL_LIMIAR: Record<keyof ReputationThresholds, string> = {
  prata: "Prata",
  ouro: "Ouro",
  platina: "Platina",
  diamante: "Diamante",
  mestre: "Mestre",
  elite: "Elite",
  lendario: "Lendário",
};

/**
 * Aba "Configuração" — pesos/limiares da fórmula de reputação (ver
 * `apps.social.services.recalculate_user_stats`), antes fixos no código,
 * agora lidos de `SiteConfig.config["reputation_weights"/"reputation_
 * thresholds"/"reputation_min_predictions"]` (mesmo endpoint já usado por
 * `Settings.tsx`/`registrationInviteOnly`). Mudanças só valem a partir da
 * PRÓXIMA vez que a reputação de cada usuário for recalculada (ao resolver
 * um novo palpite) — não reprocessa o histórico existente.
 */
export function ConfiguracaoTab() {
  const { data: config, isLoading } = useSiteConfig();
  const atualizar = useUpdateSiteConfig();

  const [pesos, setPesos] = useState<ReputationWeights | null>(null);
  const [limiares, setLimiares] = useState<ReputationThresholds | null>(null);
  const [minPrevisoes, setMinPrevisoes] = useState(20);
  const [mensagem, setMensagem] = useState<string | null>(null);

  useEffect(() => {
    if (!config) return;
    setPesos(config.reputation_weights);
    setLimiares(config.reputation_thresholds);
    setMinPrevisoes(config.reputation_min_predictions);
  }, [config]);

  if (isLoading || !pesos || !limiares) return <LoadingState />;

  const somaPesos = Object.values(pesos).reduce((soma, v) => soma + v, 0);

  async function handleSalvar(event: React.FormEvent) {
    event.preventDefault();
    setMensagem(null);
    await atualizar.mutateAsync({
      reputation_weights: pesos!,
      reputation_thresholds: limiares!,
      reputation_min_predictions: minPrevisoes,
    });
    setMensagem("Configuração salva.");
  }

  return (
    <form onSubmit={handleSalvar} className="max-w-2xl space-y-6">
      <div>
        <h3 className="mb-1 font-serif text-base font-bold text-stone-900">Pesos da reputação</h3>
        <p className={`mb-3 text-xs ${Math.abs(somaPesos - 1) > 0.01 ? "text-amber-600" : "text-stone-500"}`}>
          Soma atual: {somaPesos.toFixed(2)} {Math.abs(somaPesos - 1) > 0.01 && "— o ideal é somar 1.00, mas o backend aceita qualquer distribuição."}
        </p>
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3">
          {(Object.keys(pesos) as (keyof ReputationWeights)[]).map((chave) => (
            <div key={chave}>
              <label className={classeLabel}>{LABEL_PESO[chave]}</label>
              <input
                type="number"
                step="0.01"
                min={0}
                max={1}
                className={classeInput}
                value={pesos[chave]}
                onChange={(e) => setPesos((p) => (p ? { ...p, [chave]: Number(e.target.value) } : p))}
              />
            </div>
          ))}
        </div>
      </div>

      <div>
        <label className={classeLabel}>Mínimo de previsões pra reputação "valer o cálculo cheio"</label>
        <input
          type="number"
          min={1}
          className={`${classeInput} max-w-40`}
          value={minPrevisoes}
          onChange={(e) => setMinPrevisoes(Number(e.target.value))}
        />
        <p className="mt-1 text-[10px] text-stone-400">Abaixo disso, a reputação é amortecida proporcionalmente (fórmula em `recalculate_user_stats`).</p>
      </div>

      <div>
        <h3 className="mb-1 font-serif text-base font-bold text-stone-900">Limiares de faixa (reputação mínima 0-100)</h3>
        <p className="mb-3 text-xs text-stone-500">Bronze é sempre o piso (reputação abaixo de Prata).</p>
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          {(Object.keys(limiares) as (keyof ReputationThresholds)[]).map((chave) => (
            <div key={chave}>
              <label className={classeLabel}>{LABEL_LIMIAR[chave]}</label>
              <input
                type="number"
                min={0}
                max={100}
                className={classeInput}
                value={limiares[chave]}
                onChange={(e) => setLimiares((l) => (l ? { ...l, [chave]: Number(e.target.value) } : l))}
              />
            </div>
          ))}
        </div>
      </div>

      {mensagem && <p className="border border-emerald-300 bg-emerald-50 p-2 text-xs text-emerald-700">{mensagem}</p>}

      <button
        type="submit"
        disabled={atualizar.isPending}
        className="bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50"
      >
        {atualizar.isPending ? "Salvando..." : "Salvar configuração"}
      </button>
    </form>
  );
}
