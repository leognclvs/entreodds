import { clsx } from "clsx";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";

import { MatchBettingCard } from "@/components/boloes/MatchBettingCard";
import { PullMatchesPanel } from "@/components/boloes/PullMatchesPanel";
import { ResolveMarketPanel } from "@/components/boloes/ResolveMarketPanel";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useAuth } from "@/hooks/useAuth";
import { isAdminEmail } from "@/lib/adminAccess";
import {
  useBolao,
  useBolaoMatches,
  useBolaoParticipants,
  useFinalizeBolao,
  useJoinBolao,
  useMyBolaoParticipation,
  useMyBolaoPredictions,
  usePlaceBolaoPrediction,
} from "@/hooks/useBoloes";
import type { BolaoStatus } from "@/types/boloes";

const STATUS_LABEL: Record<BolaoStatus, string> = { aguardando: "Aguardando início", ativo: "Ativo", finalizado: "Finalizado", pausado: "Pausado" };

type Aba = "partidas" | "classificacao";

export default function BolaoPage() {
  const { id } = useParams<{ id: string }>();
  const { isAuthenticated, profile } = useAuth();
  const [aba, setAba] = useState<Aba>("partidas");
  const [erro, setErro] = useState<string | null>(null);

  const { data: bolao, isLoading: carregandoBolao } = useBolao(id);
  const { data: partidas, isLoading: carregandoPartidas } = useBolaoMatches(id);
  const { data: participantes, isLoading: carregandoParticipantes } = useBolaoParticipants(id);
  const { data: minhaParticipacao } = useMyBolaoParticipation(id);
  const { data: meusPalpites } = useMyBolaoPredictions(id);
  const entrar = useJoinBolao();
  const apostar = usePlaceBolaoPrediction();
  const finalizar = useFinalizeBolao();

  if (carregandoBolao) return <LoadingState />;
  if (!bolao) return <EmptyState title="Bolão não encontrado" />;

  const jaEntrou = Boolean(minhaParticipacao);
  const podeApostar = isAuthenticated && jaEntrou && bolao.status === "ativo";

  function apostarEm(matchId: string) {
    return (marketId: string, outcomeLabel: string, fichas: number) => {
      setErro(null);
      apostar.mutate(
        { match_id: matchId, market_id: marketId, outcome_label: outcomeLabel, fichas_wager: fichas },
        { onError: () => setErro("Não foi possível registrar o palpite.") },
      );
    };
  }

  return (
    <div className="mx-auto max-w-3xl">
      <Link to="/comunidade" className="mb-4 inline-block text-sm font-semibold text-stone-500 hover:text-stone-900">
        ← Comunidade
      </Link>

      <div className="mb-6 border-b border-stone-200 pb-6">
        <div className="mb-2 flex items-center justify-between">
          <span className="text-[10px] font-semibold tracking-widest text-stone-400 uppercase">{bolao.competition || "Bolão"}</span>
          <span className="text-xs font-bold text-stone-500 uppercase">{STATUS_LABEL[bolao.status]}</span>
        </div>
        <h2 className="font-serif text-2xl font-bold text-stone-900">{bolao.name}</h2>
        {bolao.description && <p className="mt-1 text-sm text-stone-500">{bolao.description}</p>}
        <p className="mt-2 text-xs text-stone-400">
          {new Date(bolao.start_date).toLocaleDateString("pt-BR")} — {new Date(bolao.end_date).toLocaleDateString("pt-BR")}
        </p>

        {isAuthenticated && !jaEntrou && (
          <button
            onClick={() => id && entrar.mutate(id)}
            disabled={entrar.isPending}
            className="mt-4 bg-stone-900 px-5 py-2.5 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50"
          >
            {entrar.isPending ? "Entrando..." : `Entrar no Bolão (${bolao.initial_fichas} fichas)`}
          </button>
        )}
        {jaEntrou && minhaParticipacao && (
          <p className="mt-4 text-sm text-stone-600">
            Seu saldo: <strong className="font-mono text-stone-900">{minhaParticipacao.fichas_balance} fichas</strong> ·{" "}
            <strong className="font-mono text-stone-900">{minhaParticipacao.total_points} pts</strong>
          </p>
        )}
        {!isAuthenticated && <p className="mt-4 text-sm text-stone-400">Faça login para participar deste bolão.</p>}

        {isAdminEmail(profile?.email) && bolao.status === "ativo" && (
          <button
            onClick={() => {
              if (window.confirm("Encerrar este bolão? Depois disso ninguém mais pode apostar, e o ranking final vira definitivo.")) {
                finalizar.mutate(bolao.id);
              }
            }}
            disabled={finalizar.isPending}
            className="mt-4 ml-2 border border-red-300 px-4 py-2 text-xs font-bold tracking-wide text-red-600 uppercase hover:bg-red-50 disabled:opacity-50"
          >
            {finalizar.isPending ? "Encerrando..." : "Encerrar bolão"}
          </button>
        )}
      </div>

      <div className="mb-6 flex gap-1 border-b border-stone-200">
        {(["partidas", "classificacao"] as Aba[]).map((item) => (
          <button
            key={item}
            onClick={() => setAba(item)}
            className={clsx(
              "px-3 py-2 text-xs font-semibold uppercase",
              aba === item ? "border-b-2 border-stone-900 text-stone-900" : "text-stone-400 hover:text-stone-700",
            )}
          >
            {item === "partidas" ? "Partidas" : "Classificação"}
          </button>
        ))}
      </div>

      {aba === "partidas" && isAdminEmail(profile?.email) && bolao.status !== "finalizado" && (
        <PullMatchesPanel bolaoId={bolao.id} partidasJaNoBolao={partidas ?? []} />
      )}

      {aba === "partidas" &&
        (carregandoPartidas ? (
          <LoadingState />
        ) : !partidas || partidas.length === 0 ? (
          <EmptyState title="Nenhuma partida neste bolão ainda" />
        ) : (
          <div className="space-y-3">
            {!jaEntrou && isAuthenticated && (
              <p className="border border-blue-200 bg-blue-50 p-3 text-xs text-blue-700">Entre no bolão acima para poder apostar.</p>
            )}
            {erro && <p className="border border-red-300 bg-red-50 p-3 text-xs text-red-700">{erro}</p>}
            {partidas.map((m) => (
              <div key={m.id}>
                <MatchBettingCard
                  match={m}
                  meusPalpites={(meusPalpites ?? []).filter((p) => p.match === m.id)}
                  fichasDisponiveis={minhaParticipacao?.fichas_balance ?? 0}
                  podeApostar={podeApostar && m.status === "aguardando"}
                  aoApostar={apostarEm(m.id)}
                  apostando={apostar.isPending}
                />
                {isAdminEmail(profile?.email) && <ResolveMarketPanel match={m} />}
              </div>
            ))}
          </div>
        ))}

      {aba === "classificacao" &&
        (carregandoParticipantes ? (
          <LoadingState />
        ) : !participantes || participantes.length === 0 ? (
          <EmptyState title="Ninguém entrou neste bolão ainda" />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
                  <th className="w-10 py-2 text-center">#</th>
                  <th className="py-2 text-left">Usuário</th>
                  <th className="w-20 py-2 text-center">Pontos</th>
                  <th className="w-24 py-2 text-center">Acertos</th>
                  <th className="w-20 py-2 text-center">Fichas</th>
                </tr>
              </thead>
              <tbody>
                {participantes.map((p, i) => (
                  <tr key={p.id} className="border-b border-stone-100">
                    <td className="py-2 text-center font-mono text-stone-400">{i + 1}</td>
                    <td className="py-2">
                      <Link to={`/perfil/${p.username}`} className="font-semibold text-stone-900 hover:underline">
                        {p.username}
                      </Link>
                    </td>
                    <td className="py-2 text-center font-mono font-bold text-stone-900">{p.total_points}</td>
                    <td className="py-2 text-center text-stone-600">
                      {p.total_correct}/{p.total_predictions}
                    </td>
                    <td className="py-2 text-center font-mono text-stone-600">{p.fichas_balance}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}
    </div>
  );
}
