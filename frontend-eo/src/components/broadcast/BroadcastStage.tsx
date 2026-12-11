import { useEffect, useRef, useState, type ReactNode } from "react";

import type { BroadcastData, BroadcastIncident, BroadcastMatch, BroadcastPeriod } from "@/hooks/useBroadcast";

/** Palco fixo em 1920×1080 (16:9), escalado para caber no espaço disponível. Cores próprias: não segue o tema do site. */
const WIDTH = 1920;
const HEIGHT = 1080;
const HOME = "#fbbf24";
const AWAY = "#38bdf8";
const PANEL = "rgba(10, 14, 22, 0.92)";
const PERIOD_LABEL: Record<BroadcastPeriod, string> = { ALL: "Jogo", "1ST": "1º tempo", "2ND": "2º tempo" };
const SHOT_LABEL: Record<string, string> = { goal: "Gol", save: "Defendida", miss: "Para fora", block: "Bloqueada", post: "Na trave" };

export function ScaledStage({ data, transparent }: { data?: BroadcastData; transparent?: boolean }) {
  const frame = useRef<HTMLDivElement>(null);
  const [scale, setScale] = useState(0);
  useEffect(() => {
    const element = frame.current;
    if (!element) return;
    const measure = () => setScale(Math.min(element.clientWidth / WIDTH, element.clientHeight / HEIGHT));
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(element);
    return () => observer.disconnect();
  }, []);
  return (
    <div ref={frame} className="relative h-full w-full overflow-hidden">
      <div style={{ width: WIDTH, height: HEIGHT, transform: `translate(-50%, -50%) scale(${scale})`, left: "50%", top: "50%", position: "absolute",
        background: transparent ? "transparent" : "radial-gradient(circle at 50% 0%, #1e293b 0%, #020617 70%)", color: "#f8fafc", fontFamily: "system-ui, 'Segoe UI', Roboto, sans-serif" }}>
        {data && <Stage data={data} />}
      </div>
    </div>
  );
}

function Stage({ data }: { data: BroadcastData }) {
  const { match, output } = data;
  if (output.view === "vazio") return null;
  if (!match) return <Center>{output.event_id ? "Aguardando os dados da partida…" : "Escolha uma partida no painel"}</Center>;
  if (output.view === "placar") return <LowerThird match={match} title={output.title} />;
  const period = match.periods.find((p) => p.period === output.period);
  let title = output.title;
  let body: ReactNode;
  if (output.view === "estatisticas") {
    title ||= `Estatísticas · ${PERIOD_LABEL[output.period]}`;
    body = <Statistics rows={output.stats.map((key) => period?.stats.find((s) => s.key === key)).filter((s) => s !== undefined)} />;
  } else if (output.view === "lances") {
    title ||= "Principais lances";
    body = <Incidents match={match} />;
  } else if (output.view === "finalizacoes") {
    title ||= "Mapa de finalizações";
    body = <Shots match={match} />;
  } else if (output.view === "momento") {
    title ||= "Momento do jogo";
    body = <Momentum match={match} />;
  } else {
    title ||= "Escalações";
    body = <Lineups match={match} />;
  }
  return (
    <div style={{ position: "absolute", inset: "40px 120px", display: "flex", flexDirection: "column", gap: 24 }}>
      <Scoreboard match={match} />
      <div style={{ flex: 1, minHeight: 0, background: PANEL, borderRadius: 24, padding: "28px 48px", display: "flex", flexDirection: "column" }}>
        <h2 style={{ fontSize: 34, fontWeight: 800, letterSpacing: 4, textTransform: "uppercase", textAlign: "center", color: "#94a3b8", margin: "0 0 20px" }}>{title}</h2>
        <div style={{ flex: 1, minHeight: 0 }}>{body}</div>
      </div>
    </div>
  );
}

function Center({ children }: { children: ReactNode }) {
  return <div style={{ position: "absolute", inset: 0, display: "flex", alignItems: "center", justifyContent: "center", fontSize: 44, color: "#94a3b8" }}>{children}</div>;
}

function clockText(match: BroadcastMatch) {
  if (match.status === "finished") return "FIM";
  if (match.status === "live") return match.clock === "INT" ? "INTERVALO" : match.clock ?? "AO VIVO";
  return match.starts_at ? new Date(match.starts_at * 1000).toLocaleTimeString("pt-BR", { timeZone: "America/Sao_Paulo", hour: "2-digit", minute: "2-digit" }) : "EM BREVE";
}

function Crest({ src, size }: { src: string | null; size: number }) {
  return src ? <img src={src} alt="" style={{ width: size, height: size, objectFit: "contain" }} /> : <span style={{ width: size, height: size }} />;
}

function Score({ match, size }: { match: BroadcastMatch; size: number }) {
  const { score, status } = match;
  const penalties = score.home_penalties != null && score.away_penalties != null;
  return (
    <div style={{ textAlign: "center", minWidth: size * 3 }}>
      <div style={{ fontSize: size, fontWeight: 900, lineHeight: 1, fontVariantNumeric: "tabular-nums" }}>{status === "scheduled" ? "×" : `${score.home ?? "-"} – ${score.away ?? "-"}`}</div>
      {penalties && <div style={{ fontSize: size * 0.28, color: "#94a3b8" }}>pênaltis {score.home_penalties} – {score.away_penalties}</div>}
    </div>
  );
}

function Clock({ match, size }: { match: BroadcastMatch; size: number }) {
  const live = match.status === "live";
  return <span style={{ background: live ? "#dc2626" : "#334155", borderRadius: 999, padding: "4px 22px", fontSize: size, fontWeight: 800, fontVariantNumeric: "tabular-nums", whiteSpace: "nowrap" }}>{clockText(match)}</span>;
}

function Scoreboard({ match }: { match: BroadcastMatch }) {
  const goals = (side: "home" | "away") => match.incidents.filter((i) => i.type === "goal" && i.side === side && !i.cancelled).slice().reverse()
    .map((i) => `${i.player} ${i.minute}′${i.detail === "penalty" ? " (p)" : i.detail === "ownGoal" ? " (contra)" : ""}`).join(" · ");
  const team = (side: "home" | "away") => (
    <div style={{ display: "flex", flexDirection: side === "home" ? "row-reverse" : "row", alignItems: "center", gap: 28, minWidth: 0 }}>
      <Crest src={match[side].logo} size={120} />
      <div style={{ minWidth: 0, textAlign: side === "home" ? "right" : "left" }}>
        <div style={{ fontSize: 54, fontWeight: 800, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{match[side].name}</div>
        <div style={{ height: 6, width: 120, marginLeft: side === "home" ? "auto" : 0, background: side === "home" ? HOME : AWAY, borderRadius: 3 }} />
        <div style={{ fontSize: 22, color: "#cbd5e1", marginTop: 8, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{goals(side) || " "}</div>
      </div>
    </div>
  );
  return (
    <div style={{ background: PANEL, borderRadius: 24, padding: "20px 40px", display: "grid", gridTemplateColumns: "minmax(0,1fr) auto minmax(0,1fr)", alignItems: "center", gap: 32 }}>
      {team("home")}
      <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 12 }}>
        <Score match={match} size={96} />
        <Clock match={match} size={28} />
      </div>
      {team("away")}
    </div>
  );
}

/** Placar no terço inferior, para sobrepor à imagem (use com fundo transparente). */
function LowerThird({ match, title }: { match: BroadcastMatch; title: string }) {
  const code = (side: "home" | "away") => (
    <div style={{ display: "flex", flexDirection: side === "home" ? "row" : "row-reverse", alignItems: "center", gap: 20, padding: "0 28px", borderBottom: `8px solid ${side === "home" ? HOME : AWAY}`, height: "100%" }}>
      <Crest src={match[side].logo} size={74} />
      <span style={{ fontSize: 58, fontWeight: 900 }}>{match[side].short}</span>
    </div>
  );
  return (
    <div style={{ position: "absolute", left: 0, right: 0, bottom: 70, display: "flex", flexDirection: "column", alignItems: "center", gap: 10 }}>
      {title && <div style={{ background: PANEL, borderRadius: 999, padding: "6px 30px", fontSize: 28, fontWeight: 700 }}>{title}</div>}
      <div style={{ display: "flex", alignItems: "center", height: 120, background: PANEL, borderRadius: 18, overflow: "hidden" }}>
        {code("home")}
        <div style={{ padding: "0 24px" }}><Score match={match} size={70} /></div>
        {code("away")}
        <div style={{ padding: "0 28px" }}><Clock match={match} size={32} /></div>
      </div>
    </div>
  );
}

function Statistics({ rows }: { rows: BroadcastMatch["periods"][number]["stats"] }) {
  if (!rows.length) return <Waiting>Estatísticas ainda não publicadas para este período.</Waiting>;
  return (
    <div style={{ height: "100%", display: "flex", flexDirection: "column", justifyContent: "space-evenly" }}>
      {rows.map((row) => {
        const home = Math.max(0, row.home_value ?? 0);
        const away = Math.max(0, row.away_value ?? 0);
        const total = home + away;
        return (
          <div key={row.key}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", fontSize: rows.length > 8 ? 30 : 36 }}>
              <strong style={{ width: 260, fontVariantNumeric: "tabular-nums" }}>{row.home ?? "—"}</strong>
              <span style={{ color: "#cbd5e1" }}>{row.label}</span>
              <strong style={{ width: 260, textAlign: "right", fontVariantNumeric: "tabular-nums" }}>{row.away ?? "—"}</strong>
            </div>
            <div style={{ display: "flex", gap: 8, height: 10, marginTop: 4 }}>
              <div style={{ flex: 1, display: "flex", justifyContent: "flex-end", background: "#1e293b", borderRadius: 5 }}><div style={{ width: `${total ? (home / total) * 100 : 0}%`, background: HOME, borderRadius: 5, transition: "width .6s" }} /></div>
              <div style={{ flex: 1, background: "#1e293b", borderRadius: 5 }}><div style={{ height: "100%", width: `${total ? (away / total) * 100 : 0}%`, background: AWAY, borderRadius: 5, transition: "width .6s" }} /></div>
            </div>
          </div>
        );
      })}
    </div>
  );
}

function Waiting({ children }: { children: ReactNode }) {
  return <div style={{ height: "100%", display: "flex", alignItems: "center", justifyContent: "center", fontSize: 38, color: "#94a3b8" }}>{children}</div>;
}

function Icon({ incident }: { incident: BroadcastIncident }) {
  if (incident.type === "card") {
    return <span style={{ display: "inline-block", width: 28, height: 40, borderRadius: 4, background: incident.detail === "yellow" ? "#facc15" : "#ef4444" }} />;
  }
  const text = incident.type === "goal" ? "⚽" : incident.type === "substitution" ? "⇄" : incident.type === "varDecision" ? "VAR" : "✕";
  return <span style={{ fontSize: incident.type === "varDecision" ? 24 : 38, fontWeight: 900, color: incident.type === "substitution" ? "#4ade80" : undefined }}>{text}</span>;
}

function describe(incident: BroadcastIncident) {
  if (incident.type === "goal") return { main: `GOL${incident.detail === "penalty" ? " de pênalti" : incident.detail === "ownGoal" ? " contra" : ""} · ${incident.player}`, extra: incident.other ? `Assistência: ${incident.other}` : "" };
  if (incident.type === "card") return { main: incident.player, extra: incident.detail === "yellow" ? "Cartão amarelo" : incident.detail === "yellowRed" ? "Segundo amarelo" : "Cartão vermelho" };
  if (incident.type === "substitution") return { main: `Entra ${incident.player}`, extra: incident.other ? `Sai ${incident.other}` : "" };
  if (incident.type === "varDecision") return { main: "Revisão do VAR", extra: incident.player };
  return { main: "Pênalti perdido", extra: incident.player };
}

function Incidents({ match }: { match: BroadcastMatch }) {
  const rows = match.incidents.filter((i) => !i.cancelled || i.type === "varDecision").slice(0, 7);
  if (!rows.length) return <Waiting>Nenhum lance registrado até agora.</Waiting>;
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
      {rows.map((incident, index) => {
        const { main, extra } = describe(incident);
        const home = incident.side === "home";
        return (
          <div key={incident.id ?? index} style={{ display: "grid", gridTemplateColumns: "1fr 140px 1fr", alignItems: "center", height: 72, lineHeight: 1.15, flexShrink: 0, background: incident.type === "goal" ? "rgba(255,255,255,.1)" : undefined, borderRadius: 12 }}>
            <div style={{ gridColumn: home ? 1 : 3, gridRow: 1, display: "flex", flexDirection: home ? "row-reverse" : "row", alignItems: "center", gap: 22, padding: "0 20px", textAlign: home ? "right" : "left" }}>
              <span style={{ width: 60, textAlign: "center" }}><Icon incident={incident} /></span>
              <span><span style={{ display: "block", fontSize: 32, fontWeight: 700 }}>{main}</span><span style={{ display: "block", fontSize: 22, color: "#94a3b8" }}>{extra}</span></span>
            </div>
            <div style={{ gridColumn: 2, gridRow: 1, textAlign: "center", fontSize: 32, fontWeight: 900, color: home ? HOME : AWAY }}>{incident.minute}{incident.added ? `+${incident.added}` : ""}′</div>
          </div>
        );
      })}
    </div>
  );
}

function Shots({ match }: { match: BroadcastMatch }) {
  if (!match.shots.length) return <Waiting>Nenhuma finalização publicada até agora.</Waiting>;
  const summary = (side: "home" | "away") => {
    const list = match.shots.filter((s) => s.side === side);
    return { total: list.length, goals: list.filter((s) => s.type === "goal").length, xg: list.reduce((t, s) => t + (s.xg ?? 0), 0) };
  };
  const side = (key: "home" | "away") => {
    const s = summary(key);
    return (
      <div style={{ width: 300, textAlign: "center", alignSelf: "center" }}>
        <div style={{ fontSize: 40, fontWeight: 900, color: key === "home" ? HOME : AWAY }}>{match[key].short}</div>
        <div style={{ fontSize: 110, fontWeight: 900, lineHeight: 1.1 }}>{s.total}</div>
        <div style={{ fontSize: 26, color: "#94a3b8" }}>finalizações</div>
        <div style={{ fontSize: 34, fontWeight: 700, marginTop: 20 }}>xG {s.xg.toFixed(2)}</div>
        <div style={{ fontSize: 26, color: "#94a3b8" }}>{s.goals} {s.goals === 1 ? "gol" : "gols"} em finalizações</div>
      </div>
    );
  };
  const last = [...match.shots].reverse()[0];
  return (
    <div style={{ height: "100%", display: "flex", flexDirection: "column" }}>
      <div style={{ flex: 1, minHeight: 0, display: "flex", gap: 24 }}>
        {side("home")}
        {/* Mandante ataca para a direita; visitante, para a esquerda. x da fonte = distância até o gol atacado. */}
        <svg viewBox="0 0 105 68" style={{ flex: 1, minWidth: 0, height: "100%" }}>
          <rect width="105" height="68" fill="#14532d" rx="1" />
          <g fill="none" stroke="white" strokeOpacity="0.6" strokeWidth="0.3">
            <rect x="0.5" y="0.5" width="104" height="67" /><path d="M52.5 0.5V67.5" /><circle cx="52.5" cy="34" r="9.15" />
            <rect x="0.5" y="13.8" width="16.5" height="40.3" /><rect x="88" y="13.8" width="16.5" height="40.3" />
            <rect x="0.5" y="24.8" width="5.5" height="18.3" /><rect x="99" y="24.8" width="5.5" height="18.3" />
          </g>
          {match.shots.map((shot, index) => {
            const home = shot.side === "home";
            const goal = shot.type === "goal";
            return <circle key={shot.id ?? index} cx={((home ? 100 - shot.x : shot.x) / 100) * 105} cy={((home ? 100 - shot.y : shot.y) / 100) * 68}
              r={0.8 + Math.sqrt(shot.xg ?? 0.04) * 2.4} fill={home ? HOME : AWAY} fillOpacity={goal ? 1 : 0.5} stroke="white" strokeWidth={goal ? 0.7 : 0.15} />;
          })}
        </svg>
        {side("away")}
      </div>
      {last && <div style={{ textAlign: "center", fontSize: 28, marginTop: 16 }}>Última: {last.minute}′ {last.player} ({match[last.side].short}) · {SHOT_LABEL[last.type ?? ""] ?? last.type}{last.xg != null ? ` · xG ${last.xg.toFixed(2)}` : ""}</div>}
    </div>
  );
}

function Momentum({ match }: { match: BroadcastMatch }) {
  if (!match.momentum.length) return <Waiting>Momento do jogo ainda não publicado.</Waiting>;
  const last = Math.max(90, ...match.momentum.map((p) => p.minute));
  const step = 1000 / last;
  return (
    <div style={{ height: "100%", display: "flex", flexDirection: "column" }}>
      <div style={{ fontSize: 32, fontWeight: 800, color: HOME }}>▲ {match.home.name}</div>
      <svg viewBox="0 0 1000 400" preserveAspectRatio="none" style={{ flex: 1, minHeight: 0, width: "100%" }}>
        <path d="M0 200H1000" stroke="#475569" strokeWidth="2" />
        <path d={`M${45 * step} 0V400`} stroke="#475569" strokeWidth="2" strokeDasharray="8 8" />
        {match.momentum.map((point) => {
          const height = (Math.min(100, Math.abs(point.value)) / 100) * 190;
          return <rect key={point.minute} x={Math.max(0, point.minute - 1) * step} width={step * 0.75} y={point.value >= 0 ? 200 - height : 200} height={height} fill={point.value >= 0 ? HOME : AWAY} />;
        })}
        {match.incidents.filter((i) => i.type === "goal" && !i.cancelled).map((goal, index) => (
          <path key={goal.id ?? index} d={`M${Math.min(last, goal.minute) * step} ${goal.side === "home" ? 6 : 394}l8 ${goal.side === "home" ? 20 : -20}h-16z`} fill="#fff" />
        ))}
      </svg>
      <div style={{ display: "flex", justifyContent: "space-between", fontSize: 32, fontWeight: 800, color: AWAY }}><span>▼ {match.away.name}</span><span style={{ color: "#94a3b8", fontSize: 24, fontWeight: 400 }}>triângulos = gols · linha tracejada = 45′</span></div>
    </div>
  );
}

function Lineups({ match }: { match: BroadcastMatch }) {
  const column = (side: "home" | "away") => {
    const block = match.lineups[side];
    const starters = block.players.filter((p) => p.starter).slice(0, 11);
    return (
      <div>
        <div style={{ fontSize: 34, fontWeight: 800, borderBottom: `5px solid ${side === "home" ? HOME : AWAY}`, paddingBottom: 6, marginBottom: 8 }}>{match[side].name}{block.formation && <span style={{ color: "#94a3b8", fontWeight: 400 }}> · {block.formation}</span>}</div>
        {starters.map((player, index) => (
          <div key={`${player.name}-${index}`} style={{ display: "flex", alignItems: "center", gap: 20, height: 48, fontSize: 30 }}>
            <span style={{ width: 52, textAlign: "right", fontWeight: 900, color: "#94a3b8" }}>{player.number}</span>
            <span style={{ flex: 1, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{player.name}</span>
            {player.rating != null && <span style={{ fontWeight: 800, background: "#1e293b", borderRadius: 8, padding: "2px 12px", fontSize: 26 }}>{player.rating.toFixed(1)}</span>}
          </div>
        ))}
      </div>
    );
  };
  if (!match.lineups.home.players.length && !match.lineups.away.players.length) return <Waiting>Escalações ainda não publicadas.</Waiting>;
  return <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 80 }}>{column("home")}{column("away")}</div>;
}
