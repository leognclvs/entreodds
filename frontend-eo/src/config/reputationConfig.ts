import type { ReputationCategory } from "@/types/social";

/**
 * Limiares de pontuação (0-100) de cada faixa de reputação — só para
 * exibição ordenada na página "Como funciona a reputação"; a categoria de
 * CADA usuário já vem pronta do backend (`UserStats.reputation_category`,
 * calculada em `apps.social.services.recalculate_user_stats`), nunca
 * recalculada aqui.
 */
export interface ReputationTier {
  key: ReputationCategory;
  label: string;
  minScore: number;
  badgeClass: string;
}

export const REPUTATION_TIERS: ReputationTier[] = [
  { key: "bronze", label: "Bronze", minScore: 0, badgeClass: "bg-orange-50 text-orange-800 border-orange-200" },
  { key: "prata", label: "Prata", minScore: 15, badgeClass: "bg-stone-100 text-stone-600 border-stone-300" },
  { key: "ouro", label: "Ouro", minScore: 30, badgeClass: "bg-amber-50 text-amber-700 border-amber-300" },
  { key: "platina", label: "Platina", minScore: 45, badgeClass: "bg-cyan-50 text-cyan-700 border-cyan-300" },
  { key: "diamante", label: "Diamante", minScore: 60, badgeClass: "bg-sky-50 text-sky-700 border-sky-300" },
  { key: "mestre", label: "Mestre", minScore: 70, badgeClass: "bg-indigo-50 text-indigo-700 border-indigo-300" },
  { key: "elite", label: "Elite", minScore: 80, badgeClass: "bg-fuchsia-50 text-fuchsia-700 border-fuchsia-300" },
  { key: "lendario", label: "Lendário", minScore: 90, badgeClass: "bg-rose-50 text-rose-700 border-rose-300" },
];
