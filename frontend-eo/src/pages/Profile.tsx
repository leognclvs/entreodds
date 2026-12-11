import { Award, Calendar, Globe, Link2, Lock, MapPin, Shield, Target, Trophy, TrendingDown, TrendingUp, Zap } from "lucide-react";
import { useMemo } from "react";
import { legacyGamesEnabled, legacyPagesEnabled } from "@/config/productFeatures";
import { Link, useParams } from "react-router-dom";

import { BarChart } from "@/components/charts/BarChart";
import { LineChart } from "@/components/charts/LineChart";
import { FollowButton } from "@/components/social/FollowButton";
import { ReputationBadge } from "@/components/social/ReputationBadge";
import { XPBar } from "@/components/social/XPBar";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useLigaHistorico, useLigaPosicaoAtual, useLigaTitulos } from "@/hooks/useLiga";
import { usePublicPredictionsByUser } from "@/hooks/usePredictions";
import { usePublicProfile } from "@/hooks/useProfile";
import { useFollowers, useFollowing, useRanking, useUserAchievements, useUserActivity, useUserStats } from "@/hooks/useSocial";
import type { PublicPrediction } from "@/types/predictions";

const MOVIMENTACAO_LABEL: Record<string, string> = {
  promovido: "Promovido",
  rebaixado: "Rebaixado",
  rebaixado_origem: "Rebaixado à origem",
};

export default function Profile() {
  const { username } = useParams<{ username: string }>();
  const perfil = usePublicProfile(username);
  const userId = perfil.data?.user;

  const stats = useUserStats(userId);
  const achievements = useUserAchievements(userId);
  const activity = useUserActivity(userId);
  const predictions = usePublicPredictionsByUser(userId);
  const followers = useFollowers(userId);
  const following = useFollowing(userId);
  const ranking = useRanking();
  const posicaoLiga = useLigaPosicaoAtual(userId);
  const historicoLiga = useLigaHistorico(userId);
  const titulosLiga = useLigaTitulos(userId);

  const rank = useMemo(() => {
    if (!userId || !ranking.data) return null;
    const idx = ranking.data.findIndex((r) => r.user_id === userId);
    return idx === -1 ? null : idx + 1;
  }, [ranking.data, userId]);

  const profitSeries = useMemo(() => {
    const resolvidas = (predictions.data ?? [])
      .filter((p) => p.status !== "pendente" && p.resolved_at)
      .sort((a, b) => new Date(a.resolved_at!).getTime() - new Date(b.resolved_at!).getTime());
    return resolvidas.reduce<{ label: string; value: number }[]>((acc, p, i) => {
      const acumulado = (acc[i - 1]?.value ?? 0) + Number(p.profit_units ?? 0);
      acc.push({ label: `#${i + 1}`, value: Math.round(acumulado * 100) / 100 });
      return acc;
    }, []);
  }, [predictions.data]);

  const marketAccuracy = useMemo(() => {
    const porMercado = new Map<string, { vitorias: number; total: number }>();
    (predictions.data ?? [])
      .filter((p) => p.status === "ganhou" || p.status === "perdeu")
      .forEach((p) => {
        const e = porMercado.get(p.market_id_legado) ?? { vitorias: 0, total: 0 };
        e.total += 1;
        if (p.status === "ganhou") e.vitorias += 1;
        porMercado.set(p.market_id_legado, e);
      });
    return [...porMercado.entries()]
      .filter(([, v]) => v.total >= 3)
      .map(([label, v]) => ({ label, value: Math.round((v.vitorias / v.total) * 1000) / 10 }));
  }, [predictions.data]);

  const probAccuracy = useMemo(() => {
    const faixas = [
      { label: "0-20%", min: 0, max: 20, vitorias: 0, total: 0 },
      { label: "20-35%", min: 20, max: 35, vitorias: 0, total: 0 },
      { label: "35-50%", min: 35, max: 50, vitorias: 0, total: 0 },
      { label: "50-70%", min: 50, max: 70, vitorias: 0, total: 0 },
      { label: "70%+", min: 70, max: Infinity, vitorias: 0, total: 0 },
    ];
    (predictions.data ?? [])
      .filter((p) => p.status === "ganhou" || p.status === "perdeu")
      .forEach((p: PublicPrediction) => {
        const prob = 100 / Number(p.odds);
        const faixa = faixas.find((f) => prob >= f.min && prob < f.max);
        if (!faixa) return;
        faixa.total += 1;
        if (p.status === "ganhou") faixa.vitorias += 1;
      });
    return faixas.filter((f) => f.total > 0).map((f) => ({ label: f.label, value: Math.round((f.vitorias / f.total) * 1000) / 10 }));
  }, [predictions.data]);

  if (perfil.isLoading) return <LoadingState />;

  if (!perfil.data) {
    return (
      <EmptyState
        icon={Lock}
        title="Perfil não encontrado"
        description="O usuário não existe ou o perfil dele é privado."
      />
    );
  }

  const p = perfil.data;
  const initials = (p.name || p.username).slice(0, 2).toUpperCase();
  const temCarreiraLiga = Boolean(posicaoLiga.data || (titulosLiga.data?.length ?? 0) > 0 || (historicoLiga.data?.length ?? 0) > 0);

  return (
    <div className="mx-auto max-w-4xl">
      {/* ── Cabeçalho ── */}
      <div className="mb-6 overflow-hidden border border-stone-200 bg-paper">
        {p.banner && (
          <div className="relative aspect-[3/1] bg-stone-200">
            <img src={p.banner} alt="" className="h-full w-full object-cover" />
          </div>
        )}
        <div className="px-6 pb-6">
          <div className={`${p.banner ? "-mt-10" : "pt-6"} flex flex-col gap-4 sm:flex-row sm:items-end`}>
            <div className="flex h-20 w-20 flex-shrink-0 items-center justify-center overflow-hidden rounded-full border-4 border-paper bg-stone-200">
              {p.avatar ? (
                <img src={p.avatar} alt="" className="h-full w-full object-cover" />
              ) : (
                <span className="font-serif text-xl font-bold text-stone-500">{initials}</span>
              )}
            </div>
            <div className="min-w-0 flex-1 pt-2">
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="font-serif text-2xl font-bold text-stone-900">{p.name || p.username}</h1>
                {legacyPagesEnabled && stats.data && <ReputationBadge category={stats.data.reputation_category} reputation={stats.data.reputation} linkToExplainer />}
              </div>
              <p className="text-xs text-stone-400">@{p.username}</p>
            </div>
            <div className="flex-shrink-0">
              <FollowButton targetId={p.user} />
            </div>
            {rank !== null && (
              <div className="flex-shrink-0 text-right">
                <p className="text-[10px] font-semibold tracking-wide text-stone-400 uppercase">Rank Global</p>
                <p className="font-serif text-xl font-bold text-stone-900">#{rank}</p>
              </div>
            )}
          </div>

          {p.bio && <p className="mt-4 max-w-xl text-sm leading-relaxed text-stone-600">{p.bio}</p>}

          <div className="mt-4 flex flex-wrap items-center gap-4 text-xs text-stone-600">
            <span>
              <strong className="font-bold">{followers.data?.length ?? 0}</strong> seguidores
            </span>
            <span>
              <strong className="font-bold">{following.data?.length ?? 0}</strong> seguindo
            </span>
          </div>

          <div className="mt-4 flex flex-wrap items-center gap-4 text-xs text-stone-400">
            {p.country && (
              <span className="flex items-center gap-1">
                <MapPin className="h-3 w-3" /> {p.country}
              </span>
            )}
            <span className="flex items-center gap-1">
              <Calendar className="h-3 w-3" /> Desde {new Date(p.created_at).toLocaleDateString("pt-BR", { month: "long", year: "numeric" })}
            </span>
            {p.social_links?.twitter && (
              <a href={p.social_links.twitter} target="_blank" rel="noreferrer" className="flex items-center gap-1 hover:text-stone-700">
                <Link2 className="h-3 w-3" /> Twitter
              </a>
            )}
            {p.social_links?.instagram && (
              <a href={p.social_links.instagram} target="_blank" rel="noreferrer" className="flex items-center gap-1 hover:text-stone-700">
                <Link2 className="h-3 w-3" /> Instagram
              </a>
            )}
            {p.social_links?.website && (
              <a href={p.social_links.website} target="_blank" rel="noreferrer" className="flex items-center gap-1 hover:text-stone-700">
                <Globe className="h-3 w-3" /> Site
              </a>
            )}
          </div>

          {legacyPagesEnabled && stats.data && <XPBar xp={stats.data.xp} level={stats.data.level} className="mt-4 max-w-xs" />}

          <Link to="/configuracoes" className="mt-4 inline-block text-xs font-semibold text-stone-500 underline underline-offset-2 hover:text-stone-800">
            Editar meu perfil →
          </Link>
        </div>
      </div>

      {/* ── Carreira na Liga ── */}
      {legacyPagesEnabled && temCarreiraLiga && (
        <div className="mb-6 border border-stone-200 bg-paper p-5">
          <h2 className="mb-4 flex items-center gap-2 font-serif text-base font-bold text-stone-900">
            <Shield className="h-4 w-4 text-blue-600" /> Carreira na Liga
          </h2>

          {posicaoLiga.data && (
            <div className="mb-4 border border-stone-100 p-3">
              <p className="mb-1 text-[10px] font-semibold tracking-wide text-stone-400 uppercase">Liga atual</p>
              <p className="text-sm font-bold text-stone-900">{posicaoLiga.data.nome_liga}</p>
              <p className="text-[10px] text-stone-400">
                {posicaoLiga.data.divisao_nome} · {Number(posicaoLiga.data.ultimo_pontos).toFixed(0)} pts na última temporada
              </p>
            </div>
          )}

          {(titulosLiga.data?.length ?? 0) > 0 && (
            <div className="mb-4">
              <p className="mb-2 text-xs font-bold tracking-wide text-stone-500 uppercase">Títulos ({titulosLiga.data!.length})</p>
              <div className="flex flex-wrap gap-2">
                {titulosLiga.data!.map((t) => (
                  <span
                    key={t.id}
                    className={`inline-flex items-center gap-1.5 border px-2.5 py-1 text-xs font-semibold ${
                      t.tipo === "campeao" ? "border-amber-300 bg-amber-50 text-amber-700" : t.tipo === "vice" ? "border-stone-300 bg-stone-100 text-stone-600" : "border-orange-200 bg-orange-50 text-orange-700"
                    }`}
                  >
                    <Trophy className="h-3 w-3" /> {t.tipo === "campeao" ? "1º lugar" : t.tipo === "vice" ? "2º lugar" : "3º lugar"}
                  </span>
                ))}
              </div>
            </div>
          )}

          {(historicoLiga.data?.length ?? 0) > 0 && (
            <div>
              <p className="mb-2 text-xs font-bold tracking-wide text-stone-500 uppercase">Linha do tempo</p>
              <div className="max-h-56 space-y-2 overflow-y-auto">
                {historicoLiga.data!.map((h) => (
                  <div key={h.id} className="flex items-center gap-2.5 text-xs text-stone-600">
                    <span className={`h-1.5 w-1.5 flex-shrink-0 rounded-full ${h.tipo === "promovido" ? "bg-emerald-600" : "bg-red-500"}`} />
                    <span className="flex-1">{MOVIMENTACAO_LABEL[h.tipo]}</span>
                    <span className="flex-shrink-0 text-[10px] text-stone-400">{new Date(h.created_at).toLocaleDateString("pt-BR")}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* ── Estatísticas de palpites ── */}
      {legacyGamesEnabled && (!stats.data || stats.data.total_predictions === 0 ? (
        <div className="border border-dashed border-stone-200 py-16 text-center text-sm text-stone-400">
          {p.name || p.username} ainda não fez nenhum palpite público.
        </div>
      ) : (
        <>
          <div className="mb-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
            <StatCard label="Previsões" value={stats.data.total_predictions.toString()} icon={Target} />
            <StatCard label="Taxa de acerto" value={`${((stats.data.wins / stats.data.total_predictions) * 100).toFixed(0)}%`} icon={Award} />
            <StatCard label="ROI" value={`${(Number(stats.data.roi) * 100).toFixed(1)}%`} icon={Number(stats.data.roi) >= 0 ? TrendingUp : TrendingDown} positive={Number(stats.data.roi) >= 0} />
            <StatCard label="Lucro (un.)" value={Number(stats.data.profit_units).toFixed(1)} icon={Number(stats.data.profit_units) >= 0 ? TrendingUp : TrendingDown} positive={Number(stats.data.profit_units) >= 0} />
            <StatCard label="Probabilidade média" value={stats.data.avg_odds ? `${(100 / Number(stats.data.avg_odds)).toFixed(0)}%` : "—"} icon={Target} />
            <StatCard label="Sequência atual" value={String(stats.data.current_streak)} icon={Zap} />
            <StatCard label="Melhor sequência" value={String(stats.data.best_streak)} icon={TrendingUp} />
            <StatCard label="Pior sequência" value={String(stats.data.worst_streak)} icon={TrendingDown} />
          </div>

          <div className="mb-6 grid grid-cols-1 gap-4 sm:grid-cols-2">
            {profitSeries.length >= 2 && (
              <div className="border border-stone-200 bg-paper p-4">
                <h3 className="mb-3 text-xs font-bold tracking-wide text-stone-500 uppercase">Evolução do lucro (unidades)</h3>
                <LineChart data={profitSeries} height={180} referenceValue={0} formatValue={(v) => v.toFixed(1)} />
              </div>
            )}
            {marketAccuracy.length > 0 && (
              <div className="border border-stone-200 bg-paper p-4">
                <h3 className="mb-3 text-xs font-bold tracking-wide text-stone-500 uppercase">Taxa de acerto por mercado</h3>
                <BarChart data={marketAccuracy} height={180} formatValue={(v) => `${v}%`} />
              </div>
            )}
            {probAccuracy.length > 0 && (
              <div className="border border-stone-200 bg-paper p-4">
                <h3 className="mb-3 text-xs font-bold tracking-wide text-stone-500 uppercase">Taxa de acerto por faixa de probabilidade</h3>
                <BarChart data={probAccuracy} height={180} formatValue={(v) => `${v}%`} />
              </div>
            )}
          </div>
        </>
      ))}

      {/* ── Conquistas (ideia futura: XP, nível e conquistas — ver `legacyPagesEnabled`) ── */}
      {legacyPagesEnabled && (achievements.data?.length ?? 0) > 0 && (
        <div className="mb-6 border border-stone-200 bg-paper p-5">
          <h2 className="mb-4 font-serif text-base font-bold text-stone-900">Conquistas ({achievements.data!.length})</h2>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {achievements.data!.map((a) => (
              <div key={a.id} title={a.achievement_detail.description ?? ""} className="border border-stone-100 p-3 text-center">
                <Trophy className="mx-auto mb-1.5 h-5 w-5 text-amber-500" />
                <p className="text-xs font-bold text-stone-800">{a.achievement_detail.name}</p>
                <p className="mt-0.5 text-[10px] text-stone-400">{new Date(a.unlocked_at).toLocaleDateString("pt-BR")}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* ── Atividade recente ── */}
      {(activity.data?.length ?? 0) > 0 && (
        <div className="border border-stone-200 bg-paper p-5">
          <h2 className="mb-4 font-serif text-base font-bold text-stone-900">Atividade recente</h2>
          <div className="space-y-3">
            {activity.data!.slice(0, 20).map((ev) => (
              <div key={ev.id} className="flex items-center gap-3 text-sm">
                <span className="h-1.5 w-1.5 flex-shrink-0 rounded-full bg-stone-300" />
                <span className="flex-1 text-stone-600">{describeActivity(ev.type, ev.data)}</span>
                <span className="flex-shrink-0 text-[10px] text-stone-400">{new Date(ev.created_at).toLocaleDateString("pt-BR")}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

/** Traduz `ActivityEvent.type`/`data` em uma frase legível — hoje o único tipo emitido pelo backend é `"level_up"` (ver `apps.social.services`); outros tipos futuros caem no fallback genérico. */
function describeActivity(type: string, data: Record<string, unknown>): string {
  if (type === "level_up") return `Alcançou o nível ${data.level ?? "?"}`;
  return type.replace(/_/g, " ");
}

function StatCard({ label, value, icon: Icon, positive }: { label: string; value: string; icon: typeof Target; positive?: boolean }) {
  const cor = positive === undefined ? "text-stone-900" : positive ? "text-emerald-700" : "text-red-600";
  return (
    <div className="border border-stone-200 bg-paper p-3">
      <p className="mb-1 text-[10px] font-semibold tracking-wide text-stone-400 uppercase">{label}</p>
      <p className={`flex items-center gap-1 text-lg font-bold ${cor}`}>
        <Icon className="h-3.5 w-3.5" /> {value}
      </p>
    </div>
  );
}
