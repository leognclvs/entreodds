import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";
import { MATCH_STAT_FIELDS } from "@/types/catalogAdmin";
import type { MatchFormInput } from "@/types/catalogAdmin";

interface Props {
  form: MatchFormInput;
  atualizarCampo: <K extends keyof MatchFormInput>(campo: K, valor: MatchFormInput[K]) => void;
}

/** `<input type="number" step="...">` compatível com as casas decimais do campo — 2 → "0.01", 1 → "0.1", sem decimais → "1". */
function passoDoInput(decimals?: number): string {
  return decimals ? `0.${"0".repeat(decimals - 1)}1` : "1";
}

/** Aba "Estatísticas": os 10 campos típicos de `Match` (posse, finalizações, xG...), casa e fora lado a lado — mesmos campos que alimentam a tabela de classificação e a aba pública de estatísticas da partida (ver `apps.catalog.standings`). */
export function MatchStatsTab({ form, atualizarCampo }: Props) {
  function atualizarPar(chave: string, lado: "home" | "away", valor: number) {
    const atual = form.stats[chave] ?? { home: 0, away: 0 };
    atualizarCampo("stats", { ...form.stats, [chave]: { ...atual, [lado]: valor } });
  }

  return (
    <div>
      <div className="mb-3 grid grid-cols-[1fr_1fr] gap-4 text-center text-[11px] font-bold tracking-wide text-stone-500 uppercase">
        <span>{form.home_team_name || "Casa"}</span>
        <span>{form.away_team_name || "Visitante"}</span>
      </div>
      <div className="space-y-3">
        {MATCH_STAT_FIELDS.map((campo) => {
          const par = form.stats[campo.key] ?? { home: 0, away: 0 };
          return (
            <div key={campo.key} className="border border-stone-200 p-3">
              <p className={`${classeLabel} mb-2 text-center`}>
                {campo.label}
                {campo.suffix && ` (${campo.suffix})`}
              </p>
              <div className="grid grid-cols-2 gap-4">
                <input
                  type="number"
                  step={passoDoInput(campo.decimals)}
                  className={classeInput}
                  value={par.home}
                  onChange={(e) => atualizarPar(campo.key, "home", Number(e.target.value))}
                />
                <input
                  type="number"
                  step={passoDoInput(campo.decimals)}
                  className={classeInput}
                  value={par.away}
                  onChange={(e) => atualizarPar(campo.key, "away", Number(e.target.value))}
                />
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
