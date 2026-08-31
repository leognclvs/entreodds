import { useState } from "react";

import { LoadingState } from "@/components/ui/LoadingState";
import { useCompetitions } from "@/hooks/useCatalog";
import { useGrantRankingRewards, useRanking } from "@/hooks/useSocial";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";
import { RANKING_SCOPE_LABEL, type RankingScope } from "@/types/social";

const ESCOPOS: RankingScope[] = ["geral", "semana", "mes", "temporada", "campeonato", "pais"];

/**
 * Aba "Premiar" — concede o mesmo valor de Tackle aos N primeiros de um
 * recorte do ranking, de uma vez (`POST /social/ranking/reward/`). Pra
 * prêmios diferentes por posição, repita a operação com `topN` menor e
 * outro valor.
 */
export function PremiarTab() {
  const [escopo, setEscopo] = useState<RankingScope>("geral");
  const [competitionName, setCompetitionName] = useState("");
  const [country, setCountry] = useState("");
  const [topN, setTopN] = useState(3);
  const [tackleAmount, setTackleAmount] = useState(500);
  const [descricao, setDescricao] = useState("");
  const [resultado, setResultado] = useState<string[] | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  const { data: competicoes } = useCompetitions();
  const { data: ranking, isLoading } = useRanking({
    scope: escopo,
    competition: escopo === "campeonato" ? competitionName || undefined : undefined,
    country: escopo === "pais" ? country || undefined : undefined,
  });
  const premiar = useGrantRankingRewards();

  const topPreview = (ranking ?? []).slice(0, topN);
  const escopoValido = escopo !== "campeonato" || Boolean(competitionName);
  const escopoValidoPais = escopo !== "pais" || Boolean(country);

  async function handlePremiar() {
    setErro(null);
    setResultado(null);
    try {
      const resposta = await premiar.mutateAsync({
        scope: escopo,
        competition: escopo === "campeonato" ? competitionName : undefined,
        country: escopo === "pais" ? country : undefined,
        top_n: topN,
        tackle_amount: tackleAmount,
        description: descricao || undefined,
      });
      setResultado(resposta.premiados.map((p) => p.username));
    } catch {
      setErro("Não foi possível conceder os prêmios.");
    }
  }

  return (
    <div className="max-w-2xl">
      <div className="mb-4 grid grid-cols-1 gap-4 sm:grid-cols-2">
        <div>
          <label className={classeLabel}>Escopo do ranking</label>
          <select className={classeInput} value={escopo} onChange={(e) => setEscopo(e.target.value as RankingScope)}>
            {ESCOPOS.map((s) => (
              <option key={s} value={s}>
                {RANKING_SCOPE_LABEL[s]}
              </option>
            ))}
          </select>
        </div>

        {escopo === "campeonato" && (
          <div>
            <label className={classeLabel}>Competição</label>
            <select className={classeInput} value={competitionName} onChange={(e) => setCompetitionName(e.target.value)}>
              <option value="">Selecione...</option>
              {(competicoes ?? []).map((c) => (
                <option key={c.id} value={c.name}>
                  {c.name}
                </option>
              ))}
            </select>
          </div>
        )}

        {escopo === "pais" && (
          <div>
            <label className={classeLabel}>País</label>
            <input className={classeInput} value={country} onChange={(e) => setCountry(e.target.value)} placeholder="Ex.: Brasil" />
          </div>
        )}
      </div>

      <div className="mb-4 grid grid-cols-2 gap-4">
        <div>
          <label className={classeLabel}>Premiar os N primeiros</label>
          <input type="number" min={1} max={50} className={classeInput} value={topN} onChange={(e) => setTopN(Number(e.target.value))} />
        </div>
        <div>
          <label className={classeLabel}>Tackle por pessoa</label>
          <input type="number" min={1} className={classeInput} value={tackleAmount} onChange={(e) => setTackleAmount(Number(e.target.value))} />
        </div>
      </div>

      <div className="mb-4">
        <label className={classeLabel}>Descrição (opcional, aparece no extrato de cada premiado)</label>
        <input className={classeInput} value={descricao} onChange={(e) => setDescricao(e.target.value)} placeholder="Ex.: Prêmio do ranking semanal" />
      </div>

      <div className="mb-4 border border-stone-200 bg-white p-4">
        <p className="mb-2 text-xs font-bold tracking-wider text-stone-500 uppercase">Prévia — quem será premiado</p>
        {!escopoValido || !escopoValidoPais ? (
          <p className="text-xs text-stone-400">Preencha o filtro do escopo escolhido.</p>
        ) : isLoading ? (
          <LoadingState label="Calculando ranking..." />
        ) : topPreview.length === 0 ? (
          <p className="text-xs text-stone-400">Nenhum usuário nesse recorte ainda.</p>
        ) : (
          <ol className="space-y-1 text-sm">
            {topPreview.map((r, i) => (
              <li key={r.user_id} className="flex items-center justify-between">
                <span>
                  <span className="mr-2 font-mono text-stone-400">{i + 1}º</span>
                  <span className="font-semibold text-stone-900">{r.username}</span>
                </span>
                <span className="font-mono text-stone-500">+{tackleAmount} Tackle</span>
              </li>
            ))}
          </ol>
        )}
      </div>

      {erro && <p className="mb-3 border border-red-300 bg-red-50 p-2 text-xs text-red-700">{erro}</p>}
      {resultado && (
        <p className="mb-3 border border-emerald-300 bg-emerald-50 p-2 text-xs text-emerald-700">
          Prêmios concedidos a: {resultado.join(", ")}.
        </p>
      )}

      <button
        onClick={handlePremiar}
        disabled={premiar.isPending || !escopoValido || !escopoValidoPais || topPreview.length === 0}
        className="bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50"
      >
        {premiar.isPending ? "Concedendo..." : `Conceder Tackle aos ${Math.min(topN, topPreview.length)} primeiros`}
      </button>
    </div>
  );
}
