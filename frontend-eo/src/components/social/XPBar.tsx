/**
 * Barra de progresso de XP até o próximo nível. Curva de XP replicada de
 * `apps.social.services.xp_para_nivel` (backend): `xp_para_nivel(n) = 25n² +
 * 75n` — recalculada aqui só pra desenhar a barra (o NÍVEL em si sempre vem
 * pronto do backend em `UserStats.level`, nunca calculado no cliente).
 */
function xpParaNivel(nivel: number): number {
  return 25 * nivel * nivel + 75 * nivel;
}

export function XPBar({ xp, level, className = "" }: { xp: number; level: number; className?: string }) {
  const xpNivelAtual = xpParaNivel(level - 1);
  const xpProximoNivel = xpParaNivel(level);
  const faixa = xpProximoNivel - xpNivelAtual;
  const progresso = faixa > 0 ? Math.max(0, Math.min(100, ((xp - xpNivelAtual) / faixa) * 100)) : 100;

  return (
    <div className={className}>
      <div className="mb-1 flex items-center justify-between text-[10px] font-semibold tracking-wide text-stone-500 uppercase">
        <span>Nível {level}</span>
        <span>
          {xp.toLocaleString("pt-BR")} / {xpProximoNivel.toLocaleString("pt-BR")} XP
        </span>
      </div>
      <div className="h-1.5 w-full overflow-hidden bg-stone-100">
        <div className="h-full bg-emerald-600 transition-all" style={{ width: `${progresso}%` }} />
      </div>
    </div>
  );
}
