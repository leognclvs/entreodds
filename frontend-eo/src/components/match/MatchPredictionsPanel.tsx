import { ChevronDown, ChevronRight, Sparkles, Target } from "lucide-react";
import { useState } from "react";
import { legacyGamesEnabled } from "@/config/productFeatures";
import { Link } from "react-router-dom";

import { useAuth } from "@/hooks/useAuth";
import { useCreatePublicPrediction } from "@/hooks/usePredictions";
import { MARKET_CATEGORY_LABEL, type Market, type MarketCategory, type MatchPrediction } from "@/types/predictions";

interface ContextoPartida {
  fixtureId: string;
  homeTeamName: string;
  awayTeamName: string;
  matchDate: string;
  competition: string;
  podePalpitar: boolean;
}

interface SelecaoAtiva {
  marketId: string;
  outcome: Market["outcomes"][number];
}

function OutcomeRow({
  outcome, favorito, podePalpitar, onPalpitar,
}: {
  outcome: Market["outcomes"][number];
  favorito: boolean;
  podePalpitar: boolean;
  onPalpitar: () => void;
}) {
  const pct = outcome.probability * 100;
  return (
    <div className="group py-1.5">
      <div className="mb-1 flex items-center justify-between gap-2 text-xs">
        <span className={favorito ? "font-bold text-stone-900" : "text-stone-600"}>{outcome.label}</span>
        <span className="flex items-center gap-2">
          <span className="font-mono text-stone-500">{pct.toFixed(1)}%</span>
          {podePalpitar && (
            <button
              onClick={onPalpitar}
              className="flex items-center gap-1 border border-stone-200 px-1.5 py-0.5 text-[10px] font-bold text-stone-500 uppercase opacity-0 hover:border-stone-900 hover:text-stone-900 group-hover:opacity-100"
              title="Palpitar nesta seleção"
            >
              <Target className="h-2.5 w-2.5" /> Palpitar
            </button>
          )}
        </span>
      </div>
      <div className="h-1 w-full overflow-hidden bg-stone-100">
        <div className={favorito ? "h-full bg-stone-900" : "h-full bg-stone-300"} style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

function MarketCard({ market, podePalpitar, onPalpitar }: { market: Market; podePalpitar: boolean; onPalpitar: (o: Market["outcomes"][number]) => void }) {
  const maiorProbabilidade = Math.max(...market.outcomes.map((o) => o.probability));
  return (
    <div className="border border-stone-200 p-3">
      <p className="mb-2 text-xs font-bold text-stone-900">{market.name}</p>
      <div className="divide-y divide-stone-50">
        {market.outcomes.map((o) => (
          <OutcomeRow
            key={o.label}
            outcome={o}
            favorito={o.probability === maiorProbabilidade}
            podePalpitar={podePalpitar}
            onPalpitar={() => onPalpitar(o)}
          />
        ))}
      </div>
    </div>
  );
}

function CategoryGroup({
  categoria, markets, defaultOpen, podePalpitar, onPalpitar,
}: {
  categoria: MarketCategory; markets: Market[]; defaultOpen: boolean;
  podePalpitar: boolean; onPalpitar: (marketId: string, o: Market["outcomes"][number]) => void;
}) {
  const [aberto, setAberto] = useState(defaultOpen);
  return (
    <div className="mb-3 border border-stone-200 bg-white">
      <button
        onClick={() => setAberto((v) => !v)}
        className="flex w-full items-center gap-2 px-4 py-3 text-left hover:bg-stone-50"
      >
        {aberto ? <ChevronDown size={15} className="text-stone-400" /> : <ChevronRight size={15} className="text-stone-400" />}
        <h4 className="font-serif font-bold text-stone-900">{MARKET_CATEGORY_LABEL[categoria]}</h4>
        <span className="ml-auto text-[10px] tracking-wider text-stone-400 uppercase">{markets.length} mercados</span>
      </button>
      {aberto && (
        <div className="grid gap-3 px-4 pb-4 sm:grid-cols-2">
          {markets.map((m) => (
            <MarketCard key={m.id} market={m} podePalpitar={podePalpitar} onPalpitar={(o) => onPalpitar(m.id, o)} />
          ))}
        </div>
      )}
    </div>
  );
}

/** Barra fixa que aparece quando uma seleção foi escolhida pra virar palpite público — pede a "confiança" (1-10) e confirma. */
function BarraDePalpite({
  selecao, contexto, onFechar,
}: {
  selecao: SelecaoAtiva;
  contexto: ContextoPartida;
  onFechar: () => void;
}) {
  const criar = useCreatePublicPrediction();
  const [unidades, setUnidades] = useState(1);
  const [erro, setErro] = useState<string | null>(null);

  async function handleConfirmar() {
    setErro(null);
    try {
      await criar.mutateAsync({
        sm_fixture_id: contexto.fixtureId,
        home_team_name: contexto.homeTeamName,
        away_team_name: contexto.awayTeamName,
        match_date: contexto.matchDate,
        competition: contexto.competition,
        market_id_legado: selecao.marketId,
        outcome_label: selecao.outcome.label,
        odds: Number(selecao.outcome.fair_odd),
        fair_odds: Number(selecao.outcome.fair_odd),
        stake_units: unidades,
      });
      onFechar();
    } catch (err) {
      const detalhe = (err as { response?: { data?: Record<string, unknown> } })?.response?.data;
      const msg = detalhe ? Object.values(detalhe).flat().join(" ") : null;
      setErro(msg || "Não foi possível registrar o palpite. Você já pode ter palpitado nesta seleção.");
    }
  }

  return (
    <div className="sticky bottom-4 z-10 mx-auto mb-4 max-w-lg border border-stone-900 bg-paper p-4 shadow-lg">
      <div className="mb-3 flex items-center justify-between">
        <div>
          <p className="text-[10px] font-bold tracking-wider text-stone-400 uppercase">Seu palpite público</p>
          <p className="text-sm font-bold text-stone-900">
            {selecao.outcome.label} <span className="font-mono text-stone-500">· {(selecao.outcome.probability * 100).toFixed(1)}%</span>
          </p>
        </div>
        <button onClick={onFechar} className="text-xs text-stone-400 hover:text-stone-700">
          cancelar
        </button>
      </div>
      <div className="mb-3 flex items-center gap-3">
        <label className="text-xs font-semibold tracking-wider text-stone-500 uppercase">Confiança</label>
        <input
          type="range" min={1} max={10} value={unidades}
          onChange={(e) => setUnidades(Number(e.target.value))}
          className="flex-1 accent-stone-900"
        />
        <span className="w-6 text-right font-mono text-sm font-bold text-stone-900">{unidades}</span>
      </div>
      {erro && <p className="mb-2 border border-red-200 bg-red-50 p-2 text-xs text-red-700">{erro}</p>}
      <button
        onClick={handleConfirmar}
        disabled={criar.isPending}
        className="w-full bg-stone-900 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50"
      >
        {criar.isPending ? "Registrando..." : "Confirmar palpite"}
      </button>
      <p className="mt-2 text-center text-[10px] text-stone-400">
        Vale ~{Math.round(10 * Number(selecao.outcome.fair_odd))} pontos na sua <Link to="/comunidade" className="underline underline-offset-2">Liga</Link> se acertar — quanto menos provável, mais pontos. Sem dinheiro envolvido.
      </p>
    </div>
  );
}

const ORDEM_CATEGORIAS: MarketCategory[] = ["resultado", "gols", "individuais", "handicap", "tempos", "especiais", "combinados"];

/**
 * Aba "Previsões": mercados calculados pelo motor próprio (`apps.predictions`) —
 * probabilidade de cada resultado possível, agrupados por
 * categoria. Puramente estatístico, não é garantia de resultado.
 *
 * Cada seleção pode virar um PALPITE PÚBLICO (`apps.calculators.
 * PublicPrediction`) — é a ÚNICA porta de entrada pra isso no site: o
 * palpite usa a própria odd calculada aqui (não a de nenhuma casa de
 * apostas) e conta ponto na Liga territorial quando acerta (ver
 * `apps.liga.services.registrar_pontos`).
 */
export function MatchPredictionsPanel({
  prediction, fixtureId, matchDate, competition, podePalpitar,
}: {
  prediction: MatchPrediction;
  fixtureId: string;
  matchDate: string;
  competition: string;
  /** Só permite palpitar em partidas que ainda não começaram — controlado por quem chama (ver `MatchPage`). */
  podePalpitar: boolean;
}) {
  const { isAuthenticated } = useAuth();
  const [selecao, setSelecao] = useState<SelecaoAtiva | null>(null);

  const porCategoria = new Map<MarketCategory, Market[]>();
  for (const m of prediction.markets) {
    if (!porCategoria.has(m.category)) porCategoria.set(m.category, []);
    porCategoria.get(m.category)!.push(m);
  }

  const contexto: ContextoPartida = {
    fixtureId, matchDate, competition, podePalpitar,
    homeTeamName: prediction.home_team,
    awayTeamName: prediction.away_team,
  };
  const habilitarPalpite = legacyGamesEnabled && podePalpitar && isAuthenticated;

  return (
    <div>
      {prediction.live_context && <div className="mb-4 border border-stone-200 px-4 py-3 text-center text-xs text-stone-600"><p className="font-semibold text-stone-900">{prediction.mode === "finished" ? "Partida encerrada" : `Previsão ao vivo · ${prediction.live_context.clock}`} · {prediction.live_context.home_score}–{prediction.live_context.away_score}</p>{prediction.mode === "live" && <p className="mt-1">Aproximadamente {Math.ceil(prediction.live_context.remaining_minutes_estimated)} minutos restantes. {prediction.live_context.stale && "Dados ao vivo sem atualização; previsão mantida no último snapshot."}</p>}</div>}
      {prediction.mode !== "finished" && <>
      <div className="mb-6 flex items-center justify-center gap-8 border border-stone-200 py-5">
        <div className="text-center">
          <p className="text-xs font-bold text-stone-900">{prediction.home_team}</p>
          <p className="font-mono text-2xl font-black text-stone-900">{prediction.lambda_home.toFixed(2)}</p>
          <p className="text-[10px] tracking-wider text-stone-400 uppercase">{prediction.mode === "live" ? "Gols adicionais esperados" : "Gols Esperados"}</p>
        </div>
        <Sparkles className="h-5 w-5 text-stone-300" />
        <div className="text-center">
          <p className="text-xs font-bold text-stone-900">{prediction.away_team}</p>
          <p className="font-mono text-2xl font-black text-stone-900">{prediction.lambda_away.toFixed(2)}</p>
          <p className="text-[10px] tracking-wider text-stone-400 uppercase">{prediction.mode === "live" ? "Gols adicionais esperados" : "Gols Esperados"}</p>
        </div>
      </div>
      </>}

      {prediction.mode === "live" && prediction.model_note && <p className="mb-4 text-center text-xs text-stone-500">{prediction.model_note} Primeiro gol, mercados por tempo e estatísticas sem modelo ao vivo não são projetados neste recorte.</p>}

      <p className="mb-4 text-center text-xs text-stone-400">
        Baseado em {prediction.matches_used.home} partidas de {prediction.home_team} e {prediction.matches_used.away} de{" "}
        {prediction.away_team}. Leitura estatística (modelo de Poisson), não é garantia de resultado.
      </p>

      {legacyGamesEnabled && podePalpitar && !isAuthenticated && (
        <p className="mb-4 text-center text-xs text-stone-500">
          <Link to="/entrar" className="underline underline-offset-2">Entre</Link> pra transformar uma seleção em palpite público.
        </p>
      )}

      {prediction.mode !== "finished" && ORDEM_CATEGORIAS.filter((c) => porCategoria.has(c)).map((categoria, i) => (
        <CategoryGroup
          key={categoria}
          categoria={categoria}
          markets={porCategoria.get(categoria)!}
          defaultOpen={i === 0}
          podePalpitar={habilitarPalpite}
          onPalpitar={(marketId, outcome) => setSelecao({ marketId, outcome })}
        />
      ))}

      {legacyGamesEnabled && selecao && <BarraDePalpite selecao={selecao} contexto={contexto} onFechar={() => setSelecao(null)} />}
    </div>
  );
}
