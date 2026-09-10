import { clsx } from "clsx";
import { Plus, RefreshCw, Trash2 } from "lucide-react";
import { useState } from "react";

import { AdminModal } from "@/components/admin/AdminModal";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import {
  useAdminApiLeagues,
  useApiFootballStatus,
  useCreateApiLeague,
  useDeleteApiLeague,
  useRefreshApiLeague,
  useUpdateApiLeague,
  type ApiLeague,
} from "@/hooks/useApiFootball";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";

function formatarData(iso: string | null): string {
  if (!iso) return "nunca";
  return new Date(iso).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
}

/**
 * Ligas (api-football) — controla quais campeonatos+temporadas a tela de
 * Estatísticas expõe, lendo da api-football via `apps.apifootball` (cache
 * com TTL, plano free = 100 req/dia). Aqui NÃO se cadastra time/jogador/
 * partida: só se aponta o `id` da liga na api-football e a temporada; nome,
 * país e escudo vêm da própria API no cadastro.
 */
export default function AdminApiFootball() {
  const { data: ligas, isLoading } = useAdminApiLeagues();
  const { data: status } = useApiFootballStatus();
  const criar = useCreateApiLeague();
  const atualizar = useUpdateApiLeague();
  const excluir = useDeleteApiLeague();
  const refresh = useRefreshApiLeague();

  const [modalAberto, setModalAberto] = useState(false);
  const [novaLiga, setNovaLiga] = useState({ api_league_id: "", season: "2024", slug: "" });
  const [erro, setErro] = useState<string | null>(null);
  const [atualizandoTudo, setAtualizandoTudo] = useState(false);

  const ageMap = new Map((status?.leagues ?? []).map((l) => [l.slug, l.caches]));

  async function aoCriar(e: React.FormEvent) {
    e.preventDefault();
    setErro(null);
    const id = Number(novaLiga.api_league_id);
    const season = Number(novaLiga.season);
    if (!id || !season) {
      setErro("Informe o id da liga e a temporada.");
      return;
    }
    try {
      await criar.mutateAsync({ api_league_id: id, season, slug: novaLiga.slug || undefined });
      setModalAberto(false);
      setNovaLiga({ api_league_id: "", season: "2024", slug: "" });
    } catch (err) {
      const detalhe =
        (err as { response?: { data?: Record<string, string[]> } })?.response?.data;
      const primeiro = detalhe && Object.values(detalhe)[0]?.[0];
      setErro(primeiro ?? "Não foi possível cadastrar a liga (id/temporada inválidos?).");
    }
  }

  function handleExcluir(lg: ApiLeague) {
    if (!window.confirm(`Remover "${lg.name}" (${lg.season}) da tela de Estatísticas?`)) return;
    excluir.mutate(lg.slug);
  }

  async function atualizarTudo() {
    if (!ligas) return;
    setAtualizandoTudo(true);
    try {
      for (const lg of ligas) {
        await refresh.mutateAsync(lg.slug);
      }
    } finally {
      setAtualizandoTudo(false);
    }
  }

  return (
    <div>
      <div className="mb-6 flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h2 className="font-serif text-2xl font-bold text-stone-900">Ligas (api-football)</h2>
          <p className="text-sm text-stone-500">
            Campeonatos exibidos na tela de Estatísticas, com dados da api-football.
          </p>
        </div>
        <button
          onClick={() => {
            setErro(null);
            setModalAberto(true);
          }}
          className="flex items-center gap-1.5 bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700"
        >
          <Plus className="h-3.5 w-3.5" /> Adicionar liga
        </button>
      </div>

      {/* Painel de cota */}
      <div className="mb-6 border border-stone-200 bg-stone-50 p-4">
        {status?.account?.error ? (
          <p className="text-sm text-red-700">{status.account.error}</p>
        ) : (
          <div className="flex flex-wrap items-center gap-x-8 gap-y-2 text-sm">
            <span>
              <span className="font-bold text-stone-900">
                {status?.account?.requests_today ?? "—"}/{status?.account?.requests_limit ?? 100}
              </span>{" "}
              <span className="text-stone-500">requisições hoje</span>
            </span>
            <span className="text-stone-500">
              Plano: <span className="font-semibold text-stone-700">{status?.account?.plan ?? "—"}</span>
            </span>
            <button
              onClick={atualizarTudo}
              disabled={atualizandoTudo || !ligas?.length}
              className="ml-auto flex items-center gap-1.5 border border-stone-300 px-3 py-1.5 text-xs font-bold tracking-wide text-stone-700 uppercase hover:bg-white disabled:opacity-50"
            >
              <RefreshCw className={clsx("h-3.5 w-3.5", atualizandoTudo && "animate-spin")} />
              {atualizandoTudo ? "Atualizando..." : "Atualizar todas"}
            </button>
          </div>
        )}
      </div>

      {isLoading ? (
        <LoadingState />
      ) : !ligas || ligas.length === 0 ? (
        <EmptyState title="Nenhuma liga cadastrada" description="Adicione uma liga pelo id da api-football." />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b-2 border-stone-900 text-xs font-bold text-stone-900">
                <th className="py-2 text-left">Liga</th>
                <th className="py-2 text-left">País</th>
                <th className="w-16 py-2 text-center">ID</th>
                <th className="w-20 py-2 text-center">Temporada</th>
                <th className="py-2 text-left">Última atualização</th>
                <th className="w-16 py-2 text-center">Ativa</th>
                <th className="w-24 py-2 text-center">Ações</th>
              </tr>
            </thead>
            <tbody>
              {ligas.map((lg) => {
                const caches = ageMap.get(lg.slug);
                return (
                  <tr key={lg.id} className="border-b border-stone-100 hover:bg-stone-50">
                    <td className="py-2.5">
                      <span className="font-semibold text-stone-900">{lg.name || `#${lg.api_league_id}`}</span>
                      <span className="ml-2 font-mono text-[11px] text-stone-400">/{lg.slug}</span>
                    </td>
                    <td className="py-2.5 text-stone-500">{lg.country || "—"}</td>
                    <td className="py-2.5 text-center font-mono text-stone-500">{lg.api_league_id}</td>
                    <td className="py-2.5 text-center text-stone-500">{lg.season}</td>
                    <td className="py-2.5 text-xs text-stone-500">
                      {caches
                        ? `C ${formatarData(caches.standings)} · P ${formatarData(caches.fixtures)} · A ${formatarData(caches.topscorers)}`
                        : "—"}
                    </td>
                    <td className="py-2.5 text-center">
                      <input
                        type="checkbox"
                        className="h-4 w-4 accent-stone-900"
                        checked={lg.is_active}
                        onChange={(e) => atualizar.mutate({ slug: lg.slug, input: { is_active: e.target.checked } })}
                      />
                    </td>
                    <td className="py-2.5">
                      <div className="flex items-center justify-center gap-2">
                        <button
                          onClick={() => refresh.mutate(lg.slug)}
                          disabled={refresh.isPending}
                          className="text-stone-400 hover:text-stone-900 disabled:opacity-40"
                          title="Atualizar agora (gasta ~3 requisições)"
                        >
                          <RefreshCw className={clsx("h-4 w-4", refresh.isPending && refresh.variables === lg.slug && "animate-spin")} />
                        </button>
                        <button
                          onClick={() => handleExcluir(lg)}
                          className="text-stone-400 hover:text-red-600"
                          title="Remover"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          <p className="mt-2 text-xs text-stone-400">C = classificação · P = partidas · A = artilheiros</p>
        </div>
      )}

      {modalAberto && (
        <AdminModal title="Adicionar liga" onClose={() => setModalAberto(false)}>
          <form onSubmit={aoCriar} className="space-y-4">
            <p className="text-xs text-stone-500">
              O id é o da liga na api-football (ex.: 71 = Brasileirão Série A, 39 = Premier League,
              2 = Champions League). O plano free só serve as temporadas 2022–2024. Nome, país e
              escudo são buscados na API ao salvar.
            </p>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className={classeLabel}>ID da liga</label>
                <input
                  type="number"
                  required
                  className={classeInput}
                  value={novaLiga.api_league_id}
                  onChange={(e) => setNovaLiga((v) => ({ ...v, api_league_id: e.target.value }))}
                />
              </div>
              <div>
                <label className={classeLabel}>Temporada</label>
                <input
                  type="number"
                  required
                  className={classeInput}
                  value={novaLiga.season}
                  onChange={(e) => setNovaLiga((v) => ({ ...v, season: e.target.value }))}
                />
              </div>
            </div>
            <div>
              <label className={classeLabel}>Slug (opcional — usado na URL /estatisticas/&lt;slug&gt;)</label>
              <input
                className={classeInput}
                placeholder="deixe em branco para gerar do nome"
                value={novaLiga.slug}
                onChange={(e) => setNovaLiga((v) => ({ ...v, slug: e.target.value }))}
              />
            </div>

            {erro && <p className="border border-red-300 bg-red-50 p-2 text-xs text-red-700">{erro}</p>}

            <div className="flex items-center gap-3 border-t border-stone-200 pt-4">
              <button
                type="submit"
                disabled={criar.isPending}
                className="bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50"
              >
                {criar.isPending ? "Buscando na API..." : "Adicionar"}
              </button>
              <button
                type="button"
                onClick={() => setModalAberto(false)}
                className="text-sm font-semibold text-stone-500 hover:text-stone-900"
              >
                Cancelar
              </button>
            </div>
          </form>
        </AdminModal>
      )}
    </div>
  );
}
