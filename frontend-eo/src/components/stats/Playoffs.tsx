import { Link } from "react-router-dom";

import { TeamLogo } from "@/components/ui/TeamLogo";
import { formatDataBR } from "@/lib/format";
import type { MatchListItem } from "@/types/catalog";

interface Confronto {
  chave: string;
  jogos: MatchListItem[];
}

/** Agrupa os jogos de um mesmo confronto (mesmo par de times) em ida e volta, na ordem da data. */
function confrontos(partidas: MatchListItem[]): Confronto[] {
  const mapa = new Map<string, MatchListItem[]>();
  for (const m of [...partidas].sort((a, b) => a.date.localeCompare(b.date))) {
    const chave = [m.home_team ?? m.home_team_name, m.away_team ?? m.away_team_name].sort().join("|");
    mapa.set(chave, [...(mapa.get(chave) ?? []), m]);
  }
  return Array.from(mapa, ([chave, jogos]) => ({ chave, jogos }));
}

function gols(jogos: MatchListItem[], time: string | null, nome: string) {
  return jogos
    .filter((j) => j.status !== "scheduled")
    .reduce((soma, j) => soma + ((j.home_team ?? j.home_team_name) === (time ?? nome) ? j.home_score : j.away_score), 0);
}

function Cartao({ confronto }: { confronto: Confronto }) {
  const primeiro = confronto.jogos[0];
  const a = { id: primeiro.home_team, nome: primeiro.home_team_name, logo: primeiro.home_team_logo };
  const b = { id: primeiro.away_team, nome: primeiro.away_team_name, logo: primeiro.away_team_logo };
  const encerrado = confronto.jogos.every((j) => j.status === "finished");
  const ga = gols(confronto.jogos, a.id, a.nome);
  const gb = gols(confronto.jogos, b.id, b.nome);
  const lado = (time: typeof a, total: number, vence: boolean) => (
    <div className={`flex items-center gap-2 px-3 py-2 text-sm ${vence ? "font-bold text-stone-900" : encerrado && ga !== gb ? "text-stone-400" : "text-stone-800"}`}>
      <TeamLogo name={time.nome} logoUrl={time.logo ?? undefined} size={20} />
      <span className="min-w-0 flex-1 truncate">{time.nome}</span>
      <span className="font-mono tabular-nums">{total}</span>
    </div>
  );
  return (
    <div className="w-full border border-stone-300 bg-paper sm:w-80">
      {lado(a, ga, encerrado && ga > gb)}
      <div className="border-t border-stone-100" />
      {lado(b, gb, encerrado && gb > ga)}
      <ul className="border-t border-stone-100 px-3 py-1.5 text-xs text-stone-600">
        {confronto.jogos.map((j, i) => (
          <li key={j.id}>
            <Link to={`/partidas/${j.id}`} className="flex items-center justify-between gap-2 hover:underline">
              <span className="text-stone-400">
                {confronto.jogos.length > 1 ? (j.leg ?? (i === 0 ? "Ida" : "Volta")) : "Jogo único"} · {formatDataBR(j.date)}
              </span>
              <span className="truncate">
                {j.home_team_name} {j.status === "scheduled" ? "x" : `${j.home_score}–${j.away_score}`} {j.away_team_name}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Aba "Playoffs": repescagens de acesso e de rebaixamento, cada confronto com seus jogos de ida e volta. */
export function Playoffs({ partidas }: { partidas: MatchListItem[] }) {
  const porTipo = new Map<string, MatchListItem[]>();
  for (const m of partidas) {
    const tipo = (m.stage ?? "Playoffs").split(" · ")[0];
    porTipo.set(tipo, [...(porTipo.get(tipo) ?? []), m]);
  }
  return (
    <div className="space-y-10">
      {Array.from(porTipo, ([tipo, lista]) => {
        const porFase = new Map<string, MatchListItem[]>();
        for (const m of lista) {
          const fase = (m.stage ?? "").split(" · ")[1] ?? "";
          porFase.set(fase, [...(porFase.get(fase) ?? []), m]);
        }
        return (
          <section key={tipo}>
            <h3 className="mb-4 font-serif text-lg font-bold text-stone-900">{tipo}</h3>
            <div className="space-y-6">
              {Array.from(porFase, ([fase, jogos]) => (
                <div key={fase}>
                  {fase && <h4 className="mb-2 text-xs font-bold tracking-widest text-stone-500 uppercase">{fase}</h4>}
                  <div className="flex flex-wrap gap-4">
                    {confrontos(jogos).map((c) => (
                      <Cartao key={c.chave} confronto={c} />
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </section>
        );
      })}
    </div>
  );
}
