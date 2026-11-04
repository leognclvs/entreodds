/** Dormant modules remain in the repository and require explicit opt-in to restore. */
export const legacyGamesEnabled = import.meta.env.VITE_LEGACY_GAME_FEATURES_ENABLED === "true";
export function restrictedPlanFeature(key: string) {
  return /exclusive_pools|strategy_simulator|bolao|bolões|boloes|tackle|aposta|bet|stake|kelly|devig|backtest|premio|reward/i.test(key);
}
