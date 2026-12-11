/** Dormant modules remain in the repository and require explicit opt-in to restore. */
export const legacyGamesEnabled = import.meta.env.VITE_LEGACY_GAME_FEATURES_ENABLED === "true";
export function restrictedPlanFeature(key: string) {
  return /exclusive_pools|strategy_simulator|bolao|bolões|boloes|tackle|aposta|bet|stake|kelly|devig|backtest|premio|reward/i.test(key);
}

/**
 * Tudo que envolve APOSTAS/PALPITES fica fora do site por enquanto: Comunidade (bolões, ranking e liga),
 * Regulamento e Reputação (regras de palpites) e as seções admin de Bolões, Ranking e Liga.
 * O código continua no repositório como IDEIA DE IMPLEMENTAÇÃO FUTURA: para reativar, defina
 * VITE_LEGACY_PAGES_ENABLED=true no .env do frontend (os bolões em si ainda dependem de `legacyGamesEnabled`).
 */
export const legacyPagesEnabled = import.meta.env.VITE_LEGACY_PAGES_ENABLED === "true";
