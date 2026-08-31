import { Plus, Trash2 } from "lucide-react";
import { useState } from "react";

import { AdminModal } from "@/components/admin/AdminModal";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { PLAYER_STAT_CATALOG, PLAYER_STAT_CATEGORY_LABEL, type PlayerStatCategory } from "@/config/playerStatCatalog";
import { useAdminPlayers } from "@/hooks/useAdminCatalog";
import {
  useAdminMatchPlayerStats,
  useCreatePlayerMatchStat,
  useDeletePlayerMatchStat,
  useUpdatePlayerMatchStat,
} from "@/hooks/useAdminMatches";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";
import type { MatchSide, PlayerMatchStatAdmin, PlayerMatchStatFormInput } from "@/types/catalogAdmin";

function valorInicial(team: MatchSide, teamName: string): PlayerMatchStatFormInput {
  return {
    player: null,
    player_name: "",
    position: "",
    jersey_number: null,
    team,
    team_name: teamName,
    is_starter: true,
    is_captain: false,
    minutes_played: 90,
    rating: 0,
    stats: {},
  };
}

function paraFormInput(p: PlayerMatchStatAdmin): PlayerMatchStatFormInput {
  const stats: Record<string, number> = {};
  for (const campo of PLAYER_STAT_CATALOG) {
    stats[campo.key] = Number(p[campo.key] ?? 0);
  }
  return {
    player: p.player,
    player_name: p.player_name,
    position: p.position,
    jersey_number: p.jersey_number,
    team: p.team,
    team_name: p.team_name,
    is_starter: p.is_starter,
    is_captain: p.is_captain,
    minutes_played: p.minutes_played,
    rating: Number(p.rating),
    stats,
  };
}

const CATEGORIAS: PlayerStatCategory[] = ["ataque", "criacao", "defesa", "goleiro", "disciplina"];

function LadoEscalacao({
  titulo, jogadores, aoAdicionar, aoEditar, aoExcluir,
}: {
  titulo: string;
  jogadores: PlayerMatchStatAdmin[];
  aoAdicionar: () => void;
  aoEditar: (p: PlayerMatchStatAdmin) => void;
  aoExcluir: (p: PlayerMatchStatAdmin) => void;
}) {
  return (
    <div>
      <div className="mb-3 flex items-center justify-between">
        <h4 className="font-serif text-base font-bold text-stone-900">{titulo}</h4>
        <button onClick={aoAdicionar} className="flex items-center gap-1 text-xs font-semibold text-stone-500 hover:text-stone-900">
          <Plus className="h-3.5 w-3.5" /> Jogador
        </button>
      </div>
      {jogadores.length === 0 ? (
        <p className="text-sm text-stone-400">Nenhum jogador cadastrado.</p>
      ) : (
        <div className="space-y-1">
          {jogadores.map((p) => (
            <div key={p.id} className="flex items-center gap-2 border-b border-stone-100 py-1.5 text-sm">
              <span className="w-6 shrink-0 text-center font-mono text-xs text-stone-400">{p.jersey_number ?? "–"}</span>
              <button onClick={() => aoEditar(p)} className="flex-1 truncate text-left font-medium text-stone-800 hover:underline">
                {p.player_name}
                {p.is_captain && <span className="ml-1 text-xs text-stone-400">(C)</span>}
                {!p.is_starter && <span className="ml-1 text-xs text-stone-400">(banco)</span>}
              </button>
              <span className="text-xs text-stone-400">{Number(p.rating) > 0 ? Number(p.rating).toFixed(1) : "—"}</span>
              <button onClick={() => aoExcluir(p)} className="text-stone-400 hover:text-red-600" title="Excluir">
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

/** Aba "Escalação": duas colunas (casa/fora), cada jogador com um modal de edição agrupado pelas mesmas categorias de `config/playerStatCatalog.ts` (Ataque/Criação/Defesa/Goleiro/Disciplina) que já dirigem a tabela pública do jogador — os 35 campos de `PlayerMatchStat` cabem ali sem precisar listar tudo de novo. */
export function MatchLineupTab({
  matchId, homeTeamName, awayTeamName, homeTeamId, awayTeamId,
}: {
  matchId: string;
  homeTeamName: string;
  awayTeamName: string;
  homeTeamId: string | null;
  awayTeamId: string | null;
}) {
  const { data: jogadores, isLoading } = useAdminMatchPlayerStats(matchId);
  const { data: elenco } = useAdminPlayers();
  const criar = useCreatePlayerMatchStat();
  const atualizar = useUpdatePlayerMatchStat();
  const excluir = useDeletePlayerMatchStat();

  const [editando, setEditando] = useState<PlayerMatchStatAdmin | null>(null);
  const [modalAberto, setModalAberto] = useState(false);
  const [form, setForm] = useState<PlayerMatchStatFormInput>(() => valorInicial("home", homeTeamName));
  const [erro, setErro] = useState<string | null>(null);

  function abrirCriacao(team: MatchSide) {
    setEditando(null);
    setForm(valorInicial(team, team === "home" ? homeTeamName : awayTeamName));
    setErro(null);
    setModalAberto(true);
  }

  function abrirEdicao(p: PlayerMatchStatAdmin) {
    setEditando(p);
    setForm(paraFormInput(p));
    setErro(null);
    setModalAberto(true);
  }

  function atualizarCampo<K extends keyof PlayerMatchStatFormInput>(campo: K, valor: PlayerMatchStatFormInput[K]) {
    setForm((f) => ({ ...f, [campo]: valor }));
  }

  function atualizarStat(chave: string, valor: number) {
    setForm((f) => ({ ...f, stats: { ...f.stats, [chave]: valor } }));
  }

  function aoSelecionarDoElenco(playerId: string) {
    if (!playerId) {
      atualizarCampo("player", null);
      return;
    }
    const jogador = (elenco ?? []).find((j) => j.id === playerId);
    setForm((f) => ({
      ...f,
      player: playerId,
      player_name: jogador?.name ?? f.player_name,
      position: jogador?.position || f.position,
      jersey_number: jogador?.number ?? f.jersey_number,
    }));
  }

  async function aoSubmeter(e: React.FormEvent) {
    e.preventDefault();
    setErro(null);
    try {
      if (editando) await atualizar.mutateAsync({ id: editando.id, matchId, input: form });
      else await criar.mutateAsync({ matchId, input: form });
      setModalAberto(false);
    } catch {
      setErro("Não foi possível salvar as estatísticas do jogador.");
    }
  }

  function handleExcluir(p: PlayerMatchStatAdmin) {
    if (!window.confirm(`Remover "${p.player_name}" da escalação?`)) return;
    excluir.mutate({ id: p.id, matchId });
  }

  if (isLoading) return <LoadingState />;

  const todos = jogadores ?? [];
  const casa = todos.filter((p) => p.team === "home");
  const fora = todos.filter((p) => p.team === "away");
  const elencoDoTime = (elenco ?? []).filter((j) => j.team === (form.team === "home" ? homeTeamId : awayTeamId));
  const salvando = criar.isPending || atualizar.isPending;

  return (
    <div>
      {todos.length === 0 && <EmptyState title="Escalação vazia" description="Adicione jogadores pelos botões abaixo." />}

      <div className="grid gap-8 sm:grid-cols-2">
        <LadoEscalacao titulo={homeTeamName || "Casa"} jogadores={casa} aoAdicionar={() => abrirCriacao("home")} aoEditar={abrirEdicao} aoExcluir={handleExcluir} />
        <LadoEscalacao titulo={awayTeamName || "Visitante"} jogadores={fora} aoAdicionar={() => abrirCriacao("away")} aoEditar={abrirEdicao} aoExcluir={handleExcluir} />
      </div>

      {modalAberto && (
        <AdminModal title={editando ? `Editar: ${editando.player_name}` : "Adicionar Jogador"} onClose={() => setModalAberto(false)}>
          <form onSubmit={aoSubmeter} className="max-h-[70vh] space-y-4 overflow-y-auto pr-1">
            <div>
              <label className={classeLabel}>Time</label>
              <select className={classeInput} value={form.team} onChange={(e) => atualizarCampo("team", e.target.value as MatchSide)}>
                <option value="home">{homeTeamName || "Casa"}</option>
                <option value="away">{awayTeamName || "Visitante"}</option>
              </select>
            </div>
            <div>
              <label className={classeLabel}>Jogador do elenco (opcional)</label>
              <select className={classeInput} value={form.player ?? ""} onChange={(e) => aoSelecionarDoElenco(e.target.value)}>
                <option value="">— Preencher manualmente —</option>
                {elencoDoTime.map((j) => (
                  <option key={j.id} value={j.id}>{j.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className={classeLabel}>Nome</label>
              <input required className={classeInput} value={form.player_name} onChange={(e) => atualizarCampo("player_name", e.target.value)} />
            </div>
            <div className="grid grid-cols-3 gap-3">
              <div>
                <label className={classeLabel}>Posição</label>
                <input className={classeInput} value={form.position} onChange={(e) => atualizarCampo("position", e.target.value)} />
              </div>
              <div>
                <label className={classeLabel}>Nº</label>
                <input
                  type="number"
                  className={classeInput}
                  value={form.jersey_number ?? ""}
                  onChange={(e) => atualizarCampo("jersey_number", e.target.value === "" ? null : Number(e.target.value))}
                />
              </div>
              <div>
                <label className={classeLabel}>Nota</label>
                <input
                  type="number"
                  step="0.1"
                  min={0}
                  max={10}
                  className={classeInput}
                  value={form.rating}
                  onChange={(e) => atualizarCampo("rating", Number(e.target.value))}
                />
              </div>
            </div>
            <div className="grid grid-cols-3 gap-3">
              <div>
                <label className={classeLabel}>Minutos</label>
                <input
                  type="number"
                  min={0}
                  max={120}
                  className={classeInput}
                  value={form.minutes_played}
                  onChange={(e) => atualizarCampo("minutes_played", Number(e.target.value))}
                />
              </div>
              <label className="mt-6 flex items-center gap-1.5 text-sm font-semibold text-stone-700">
                <input type="checkbox" className="h-4 w-4 accent-stone-900" checked={form.is_starter} onChange={(e) => atualizarCampo("is_starter", e.target.checked)} />
                Titular
              </label>
              <label className="mt-6 flex items-center gap-1.5 text-sm font-semibold text-stone-700">
                <input type="checkbox" className="h-4 w-4 accent-stone-900" checked={form.is_captain} onChange={(e) => atualizarCampo("is_captain", e.target.checked)} />
                Capitão
              </label>
            </div>

            {CATEGORIAS.map((categoria) => (
              <div key={categoria} className="border-t border-stone-200 pt-3">
                <p className="mb-2 text-[10px] font-bold tracking-widest text-stone-400 uppercase">{PLAYER_STAT_CATEGORY_LABEL[categoria]}</p>
                <div className="grid grid-cols-3 gap-3">
                  {PLAYER_STAT_CATALOG.filter((c) => c.category === categoria).map((campo) => (
                    <div key={campo.key}>
                      <label className="mb-0.5 block text-[10px] text-stone-500">{campo.label}</label>
                      <input
                        type="number"
                        step={campo.decimals ? Math.pow(10, -campo.decimals) : 1}
                        className={`${classeInput} py-1 text-xs`}
                        value={form.stats[campo.key] ?? 0}
                        onChange={(e) => atualizarStat(campo.key, Number(e.target.value))}
                      />
                    </div>
                  ))}
                </div>
              </div>
            ))}

            {erro && <p className="border border-red-300 bg-red-50 p-2 text-xs text-red-700">{erro}</p>}

            <div className="flex items-center gap-3 border-t border-stone-200 pt-4">
              <button
                type="submit"
                disabled={salvando}
                className="bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50"
              >
                {salvando ? "Salvando..." : editando ? "Salvar" : "Adicionar"}
              </button>
              <button type="button" onClick={() => setModalAberto(false)} className="text-sm font-semibold text-stone-500 hover:text-stone-900">
                Cancelar
              </button>
            </div>
          </form>
        </AdminModal>
      )}
    </div>
  );
}
