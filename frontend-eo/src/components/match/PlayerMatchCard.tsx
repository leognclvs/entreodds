import { useEffect, useRef } from "react";
import { Link } from "react-router-dom";
import { X } from "lucide-react";
import type { PlayerMatchStatRow } from "@/types/catalog";

export function PlayerMatchCard({ player, onClose }: { player: PlayerMatchStatRow; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    dialog.current?.showModal();
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => { document.body.style.overflow = previous; };
  }, []);
  const metrics = player.metrics ?? [];
  const rating = metrics.find(m => m.key === "rating");
  return <dialog ref={dialog} onCancel={onClose} onClick={e => { if (e.target === dialog.current) onClose(); }} className="fixed inset-0 m-auto max-h-[90dvh] w-[min(28rem,calc(100vw-2rem))] overflow-y-auto border border-stone-200 bg-paper p-0 text-stone-900 shadow-2xl backdrop:bg-black/60">
    <div className="sticky top-0 z-10 flex items-center gap-3 border-b border-stone-200 bg-paper p-4">
      {player.photo ? <img src={player.photo} alt="" className="h-12 w-12 rounded-full object-cover" /> : <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-stone-100 font-mono text-lg">{player.jersey_number ?? player.player_name[0]}</span>}
      <div className="min-w-0 flex-1"><h2 className="font-serif text-xl font-bold">{player.player_name}</h2><p className="text-xs text-stone-500">{player.team_name} · {player.is_starter ? "Titular" : "Reserva"}</p></div>
      {rating && <span className="bg-emerald-600 px-2 py-1 font-mono font-bold text-white" title="Nota nesta partida">{Number(rating.value).toFixed(1)}</span>}
      <button autoFocus onClick={onClose} aria-label="Fechar estatísticas do jogador" className="p-1 text-stone-400 hover:text-stone-900"><X className="h-5 w-5" /></button>
    </div>
    <div className="p-4"><p className="mb-3 text-[10px] font-semibold uppercase tracking-widest text-stone-500">Desempenho nesta partida</p>
      {player.heatmap && player.heatmap.length > 0 && <div className="mb-4"><h3 className="mb-2 text-xs font-semibold">Mapa de calor nesta partida</h3><svg viewBox="0 0 100 65" role="img" aria-label="Mapa de calor do jogador nesta partida" className="w-full bg-emerald-900"><defs><radialGradient id="heat"><stop stopColor="#fde047" stopOpacity=".65"/><stop offset="1" stopColor="#fde047" stopOpacity="0"/></radialGradient></defs><g fill="none" stroke="#d1fae5" strokeWidth=".4"><rect x="2" y="2" width="96" height="61"/><path d="M50 2V63M2 15H17V50H2M98 15H83V50H98"/><circle cx="50" cy="32.5" r="9"/></g>{player.heatmap.map((point, i) => <circle key={i} cx={point.x} cy={point.y * .65} r="5" fill="url(#heat)"/>)}</svg></div>}
      {metrics.length === 0 ? <p className="py-5 text-sm text-stone-500">Sem estatísticas publicadas para este jogador nesta partida.</p> : <dl>{metrics.map(m => <div key={m.key} className="flex justify-between gap-5 border-b border-stone-100 py-2.5"><dt className="text-sm text-stone-500">{m.label}</dt><dd className="shrink-0 font-mono text-sm font-semibold">{typeof m.value === "number" ? m.value.toLocaleString("pt-BR", { maximumFractionDigits: 2 }) : m.value}{m.unit && !String(m.value).endsWith(m.unit) ? m.unit : ""}</dd></div>)}</dl>}
      {player.player && <Link to={`/jogadores/${player.player}`} className="mt-5 block border border-stone-200 px-4 py-3 text-center text-sm font-semibold hover:border-stone-900">Ver perfil e médias por temporada</Link>}
    </div>
  </dialog>;
}
