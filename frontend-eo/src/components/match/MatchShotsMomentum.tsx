import { EmptyState } from "@/components/ui/EmptyState";

export interface MatchShot {
  id: number | null;
  minute: number | null;
  added: number | null;
  is_home: boolean;
  player: string | null;
  type: string | null;
  situation: string | null;
  body_part: string | null;
  xg: number | null;
  x: number;
  y: number;
}

export interface MatchExtras {
  shotmap?: MatchShot[];
  momentum?: { minute: number; value: number }[];
}

const TIPO: Record<string, string> = { goal: "Gol", save: "Defendida", miss: "Para fora", block: "Bloqueada", post: "Na trave" };
const COR_CASA = "#2563eb";
const COR_FORA = "#ea580c";

/** Finalizações (todas no mesmo meio-campo de ataque, gol em cima) e momentum minuto a minuto. */
export function MatchShotsMomentum({ extras, home, away }: { extras?: MatchExtras; home: string; away: string }) {
  const chutes = extras?.shotmap ?? [];
  const momentum = extras?.momentum ?? [];
  if (!chutes.length && !momentum.length) {
    return <EmptyState title="Ainda sem finalizações" description="Finalizações e momentum aparecem aqui assim que a fonte publica." />;
  }
  return (
    <div className="space-y-8">
      {chutes.length > 0 && <Finalizacoes chutes={chutes} home={home} away={away} />}
      {momentum.length > 0 && <Momentum pontos={momentum} home={home} away={away} />}
    </div>
  );
}

function Finalizacoes({ chutes, home, away }: { chutes: MatchShot[]; home: string; away: string }) {
  const por = (casa: boolean) => chutes.filter((c) => c.is_home === casa);
  const resumo = (lista: MatchShot[]) => `${lista.length} finalizações · ${lista.filter((c) => c.type === "goal").length} gols · xG ${lista.reduce((t, c) => t + (c.xg ?? 0), 0).toFixed(2)}`;
  return (
    <section>
      <h3 className="mb-2 text-xs font-bold tracking-widest text-stone-500 uppercase">Finalizações</h3>
      <div className="mb-3 grid grid-cols-2 gap-2 text-xs">
        <span style={{ color: COR_CASA }}><b>{home}</b><br />{resumo(por(true))}</span>
        <span className="text-right" style={{ color: COR_FORA }}><b>{away}</b><br />{resumo(por(false))}</span>
      </div>
      <svg viewBox="0 0 100 58" role="img" aria-label="Mapa de finalizações" className="w-full rounded-lg bg-emerald-700">
        <g fill="none" stroke="white" strokeOpacity="0.7" strokeWidth="0.4">
          <rect x="0.5" y="0.5" width="99" height="57" />
          <rect x="20" y="0.5" width="60" height="18" />
          <rect x="36" y="0.5" width="28" height="6" />
          <path d="M 38 18.5 A 12 12 0 0 0 62 18.5" />
        </g>
        {chutes.map((c, i) => {
          const gol = c.type === "goal";
          const raio = gol ? 1.9 : 0.8 + Math.sqrt(c.xg ?? 0.05) * 2;
          return (
            <circle key={c.id ?? i} cx={100 - c.y} cy={Math.min(c.x, 52) * 1.1 + 1} r={raio} fill={c.is_home ? COR_CASA : COR_FORA} fillOpacity={gol ? 1 : 0.55} stroke="white" strokeWidth={gol ? 0.6 : 0.2}>
              <title>{`${c.minute}'${c.added ? `+${c.added}` : ""} ${c.player ?? ""} — ${TIPO[c.type ?? ""] ?? c.type ?? ""}${c.xg != null ? ` · xG ${c.xg.toFixed(2)}` : ""}`}</title>
            </circle>
          );
        })}
      </svg>
      <p className="mt-1 text-[11px] text-stone-400">Círculo maior = mais perigo (xG). Gol destacado com contorno branco.</p>
    </section>
  );
}

function Momentum({ pontos, home, away }: { pontos: { minute: number; value: number }[]; home: string; away: string }) {
  const ultimo = Math.max(90, ...pontos.map((p) => p.minute));
  const largura = 100 / ultimo;
  return (
    <section>
      <h3 className="mb-2 text-xs font-bold tracking-widest text-stone-500 uppercase">Momentum</h3>
      <div className="mb-1 flex justify-between text-xs">
        <span style={{ color: COR_CASA }}>▲ {home}</span>
        <span style={{ color: COR_FORA }}>{away} ▼</span>
      </div>
      <svg viewBox="0 0 100 40" role="img" aria-label="Momentum da partida" className="w-full rounded-lg bg-stone-50" preserveAspectRatio="none">
        <line x1="0" x2="100" y1="20" y2="20" stroke="#a8a29e" strokeWidth="0.3" />
        <line x1="50" x2="50" y1="0" y2="40" stroke="#d6d3d1" strokeWidth="0.3" strokeDasharray="1 1" />
        {pontos.map((p) => {
          const altura = (Math.abs(p.value) / 100) * 19;
          return <rect key={p.minute} x={(p.minute - 1) * largura} width={largura * 0.8} y={p.value >= 0 ? 20 - altura : 20} height={altura} fill={p.value >= 0 ? COR_CASA : COR_FORA} />;
        })}
      </svg>
      <div className="flex justify-between text-[11px] text-stone-400"><span>0'</span><span>45'</span><span>{ultimo}'</span></div>
    </section>
  );
}
