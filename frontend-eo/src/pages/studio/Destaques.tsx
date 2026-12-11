import { Sparkles } from "lucide-react";
import { useState } from "react";

import { api } from "@/lib/api";
import { formatarDataAte, formatarNumero, useRunner, type CartaoDestaque, type DestaquesResultado, type Sequencias } from "./shared";
import { Aviso, ComoLer, botao } from "./ui";

/** A cor e o selo de "boa/má fase" só aparecem a partir deste nº de jogos seguidos; 1 ou 2 jogos não configuram fase (decisão do usuário, H49). */
export const MIN_FASE = 3;

type Tom = "bom" | "ruim" | "neutro";
/** Rótulo em português simples e o sentido de cada sequência. "3 gols ou mais" é neutro (azul). */
const SEQUENCIAS: Record<string, { nome: string; tom: Tom }> = {
  unbeaten: { nome: "Jogos sem perder", tom: "bom" },
  wins: { nome: "Vitórias seguidas", tom: "bom" },
  winless: { nome: "Jogos sem vencer", tom: "ruim" },
  losses: { nome: "Derrotas seguidas", tom: "ruim" },
  clean_sheets: { nome: "Jogos sem sofrer gol", tom: "bom" },
  scoring: { nome: "Jogos seguidos marcando gol", tom: "bom" },
  over_2_5: { nome: "Jogos seguidos com 3 gols ou mais", tom: "neutro" },
};
const jogos = (n: number) => `${n} ${n === 1 ? "jogo" : "jogos"}`;
const dataCurta = (iso: string | null) => (iso ? formatarDataAte(iso) : "");

/** Valor do cartão no formato da métrica (decimal, inteiro ou percentual). */
function valorCartao(c: CartaoDestaque): string {
  if (c.value === undefined) return "—";
  return c.format === "percent" ? `${formatarNumero(c.value, 1)}%` : formatarNumero(c.value, c.format === "int" ? 0 : 2);
}

type PerfilSequencias = { nome: string; cor: string; sequencias: Sequencias; recorte: number };
const TOM_AGORA: Record<Tom, { simbolo: string; classe: string }> = {
  bom: { simbolo: "▲", classe: "text-emerald-800" },
  ruim: { simbolo: "▼", classe: "text-red-700" },
  neutro: { simbolo: "●", classe: "text-blue-700" },
};
const th = "border-b border-stone-900 px-2 py-1.5 text-[13px] font-semibold text-stone-600";
const td = "h-8 border-b border-stone-200 px-2 whitespace-nowrap tabular-nums";

/** Destaques dos perfis numa tabela única: sequência atual ("Agora") e "Maior sequência" do recorte, por perfil (só placar). */
export function TabelaSequencias({ perfis }: { perfis: PerfilSequencias[] }) {
  const recorte = Math.max(...perfis.map((p) => p.recorte));
  const ate = perfis.map((p) => p.sequencias.data_until).filter(Boolean).sort().pop() ?? null;
  return (
    <div data-bloco="destaques">
      <h2 className="text-base font-semibold">Destaques</h2>
      <p className="mb-1 text-[13px] text-stone-600" title="Só gols e resultado dos jogos encerrados do recorte; adiado, cancelado e em andamento não contam nem quebram a sequência.">
        Sequências nos últimos {recorte} jogos · dados até {formatarDataAte(ate)} · ▲▼● a partir de {MIN_FASE} jogos seguidos · a maior sequência vale só para o recorte · passe o mouse para ver as datas
      </p>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr>
              <th className={`${th} text-left`} rowSpan={2}>Sequência (jogos)</th>
              {perfis.map((p) => <th key={p.nome} className={`${th} text-center`} colSpan={2}><span style={{ color: p.cor }}>●</span> {p.nome}</th>)}
            </tr>
            <tr>
              {perfis.flatMap((p) => [<th key={`${p.nome}a`} className={`${th} text-right`}>Agora</th>, <th key={`${p.nome}m`} className={`${th} text-right`}>Maior sequência</th>])}
            </tr>
          </thead>
          <tbody>
            {Object.entries(SEQUENCIAS).map(([chave, info]) => (
              <tr key={chave}>
                <td className={td}>{info.nome}</td>
                {perfis.flatMap((p) => {
                  const it = p.sequencias.items.find((i) => i.key === chave);
                  const atual = it?.current.length ?? 0;
                  const maior = it?.best.length ?? 0;
                  const dica = maior > 0 && it ? `Maior sequência: ${jogos(maior)}, de ${dataCurta(it.best.start)} a ${dataCurta(it.best.end)}` : "Sem sequência neste recorte";
                  const t = TOM_AGORA[info.tom];
                  return [
                    <td key={`${p.nome}a`} className={`${td} text-right ${atual >= MIN_FASE ? `font-semibold ${t.classe}` : atual > 0 ? "text-stone-900" : "text-stone-600"}`} title={dica}>
                      {atual >= MIN_FASE ? `${t.simbolo} ${atual}` : atual > 0 ? atual : "—"}
                    </td>,
                    <td key={`${p.nome}m`} className={`${td} text-right text-stone-600`} title={dica}>{maior > 0 ? maior : "—"}</td>,
                  ];
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

/** Cartões de destaque da competição (melhor ataque, artilheiro, cartões…), em grade de 4 por linha, sem molduras. Carrega sob demanda: a conta toca o banco inteiro do recorte. */
export function DestaquesCompeticao({ competicao, temporada, ultimos, permitido }: { competicao: string; temporada: string; ultimos: number | null; permitido: boolean }) {
  const { busy, error, run } = useRunner();
  const [dados, setDados] = useState<DestaquesResultado | null>(null);

  const carregar = () =>
    run(async () => {
      setDados((await api.post<DestaquesResultado>("/studio/highlights/", { competition: competicao, season: temporada || null, last_matches: ultimos })).data);
    });

  return (
    <section className="space-y-1 border-t border-stone-200 pt-3" aria-label="Destaques da competição" data-bloco="cartoes">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <h2 className="text-base font-semibold">Destaques da competição</h2>
        {dados && (
          <span className="text-[13px] text-stone-600" title="O Studio só enxerga o que já foi coletado; jogos posteriores a esta data ainda não estão no banco.">
            {dados.games} jogos · {dados.teams} times · dados até {formatarDataAte(dados.data_until)}
          </span>
        )}
        <span className="flex-1" />
        <button className={botao} disabled={busy || !permitido || !competicao} onClick={carregar} title="O cálculo leva alguns segundos na primeira vez.">
          <Sparkles size={13} /> {busy ? "Calculando…" : dados ? "Atualizar" : "Ver destaques"}
        </button>
      </div>
      {!competicao && <p className="text-[13px] text-stone-600">Escolha o campeonato para ver os destaques.</p>}
      {error && <Aviso tipo="erro">{error}</Aviso>}
      {dados && (
        <>
          <div className="grid gap-x-5 sm:grid-cols-2 lg:grid-cols-4">
            {dados.cards.map((c) => (
              <article key={c.key} className="border-t border-stone-200 py-2">
                <h3 className="text-[13px] text-stone-600">
                  {c.title}
                  {c.available && c.neutral && <span title="Métrica sem juízo de valor: não é melhor nem pior."> · neutro</span>}
                </h3>
                {!c.available ? (
                  <p className="text-[13px] text-stone-600">— {c.reason}</p>
                ) : (
                  <>
                    <p className="text-lg leading-tight font-semibold tabular-nums">
                      {valorCartao(c)} <span className="text-[13px] font-normal text-stone-600">{c.unit}</span>
                    </p>
                    {c.owners.map((o) => (
                      <p key={o.id} className="text-sm">
                        <strong>{o.name}</strong>{o.team && <span className="text-stone-600"> {o.team}</span>}
                      </p>
                    ))}
                    <p className="text-[13px] text-stone-600" title={c.note ?? undefined}>
                      {c.owners[0].samples}{c.owners[0].samples !== c.owners[0].games ? ` de ${c.owners[0].games}` : ""} jogos{c.owners.length > 1 ? " · empate" : ""}
                    </p>
                  </>
                )}
              </article>
            ))}
          </div>
          <ComoLer titulo="Como ler os destaques">
            {dados.notes.map((n) => <p key={n}>{n}</p>)}
            {dados.cards.filter((c) => c.available && c.note).map((c) => <p key={c.key}><strong>{c.title}:</strong> {c.note}</p>)}
            <p>Empate: todos os empatados aparecem. Cartões e faltas são “neutros”: não levam o rótulo “melhor”.</p>
          </ComoLer>
        </>
      )}
    </section>
  );
}
