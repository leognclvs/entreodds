import { useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";

import { formatLongDate } from "@/lib/format";
import { findActiveNavLink } from "@/lib/navigation";
import { LiveMatchCapsules } from "./LiveMatchCapsules";

/** Ponteiro do relógio analógico — um `<line>` cuja rotação é recalculada a cada segundo em `AnalogClock`. */
function ClockHand({ angleDeg, length, width }: { angleDeg: number; length: number; width: number }) {
  return (
    <line
      x1="12"
      y1="12"
      x2={12 + length * Math.sin((angleDeg * Math.PI) / 180)}
      y2={12 - length * Math.cos((angleDeg * Math.PI) / 180)}
      stroke="currentColor"
      strokeWidth={width}
      strokeLinecap="round"
    />
  );
}

/**
 * Relógio analógico desenhado na mão (não é um ícone de biblioteca): os
 * três ponteiros são `<line>` de um SVG 24×24, com o ângulo de cada um
 * recalculado a cada re-render a partir da hora atual — minuto e segundo
 * em graus exatos (`/60 * 360`), hora incluindo o avanço fracionário pelos
 * minutos (`(hora%12 + minuto/60) / 12 * 360`), senão o ponteiro da hora
 * "pularia" de hora em hora em vez de andar suavemente.
 */
function AnalogClock({ date }: { date: Date }) {
  const hours = date.getHours() % 12;
  const minutes = date.getMinutes();
  const seconds = date.getSeconds();

  const hourAngle = ((hours + minutes / 60) / 12) * 360;
  const minuteAngle = (minutes / 60) * 360;
  const secondAngle = (seconds / 60) * 360;

  return (
    <svg viewBox="0 0 24 24" className="h-4 w-4 text-stone-500" fill="none">
      <circle cx="12" cy="12" r="10.5" stroke="currentColor" strokeWidth="1" />
      <ClockHand angleDeg={hourAngle} length={5} width={1.5} />
      <ClockHand angleDeg={minuteAngle} length={7.5} width={1} />
      <ClockHand angleDeg={secondAngle} length={8.5} width={0.5} />
    </svg>
  );
}

/**
 * Cabeçalho em duas linhas, no espírito de um jornal impresso: uma barra
 * fina de "cabeçalho de página" (local, data, relógio) e, abaixo, o nome
 * do site como manchete tipográfica gigante — sem logo em imagem, o "Entre
 * Odds" É o logo.
 */
export function Header() {
  const [now, setNow] = useState(() => new Date());
  const location = useLocation();

  useEffect(() => {
    const id = setInterval(() => setNow(new Date()), 1000);
    return () => clearInterval(id);
  }, []);

  // Fora da Home, o nome da seção ativa vira o título gigante no lugar de
  // "Entre Odds" (ver docstring de `lib/navigation.ts`) — o `<h1>` continua
  // dentro de um `<Link to="/">`, então mesmo mostrando "Notícias" ele
  // continua funcionando como o "voltar para a home" de sempre.
  const activeLink = findActiveNavLink(location.pathname);
  const title = activeLink?.label ?? "Entre Odds";

  return (
    <header className="border-b border-stone-300">
      <div className="mx-auto grid max-w-7xl grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-1 border-b border-stone-200 px-4 py-2 text-[10px] tracking-wider text-stone-500 sm:grid-cols-[auto_minmax(0,1fr)_auto] sm:px-6 sm:text-[11px] lg:px-8">
        <span className="min-w-0 uppercase">Curitiba, Brasil • {formatLongDate(now).toUpperCase()}</span>
        <LiveMatchCapsules />
        <span className="col-start-2 row-start-1 flex shrink-0 items-center gap-2 sm:col-start-3">
          <AnalogClock date={now} />
          <span className="font-mono tabular-nums">
            {now.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit", second: "2-digit" })} GMT-3
          </span>
        </span>
      </div>

      <div className="py-6 text-center sm:py-8">
        <Link to="/">
          <h1 className="font-serif text-4xl font-black tracking-tight uppercase sm:text-5xl md:text-6xl lg:text-7xl">
            {title}
          </h1>
        </Link>
      </div>
    </header>
  );
}
