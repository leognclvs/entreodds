import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useCreateOpportunity, useRecentMatchesForSelect, useUpdateOpportunity } from "@/hooks/useAdminOdds";
import { useBettingOpportunity } from "@/hooks/useOdds";
import { recalcularMetricasDeOdd } from "@/lib/oddsMath";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";
import type { BettingOpportunityFormInput, BettingOpportunityStatus } from "@/types/odds";

const STATUSES: { id: BettingOpportunityStatus; label: string }[] = [
  { id: "pending", label: "Pendente" },
  { id: "active", label: "Ativa" },
  { id: "won", label: "Acertou" },
  { id: "lost", label: "Errou" },
  { id: "void", label: "Anulada" },
];

function paraDatetimeLocal(iso: string): string {
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function valorInicial(): BettingOpportunityFormInput {
  return {
    match: null,
    home_team: "",
    away_team: "",
    competition: "",
    match_date: paraDatetimeLocal(new Date().toISOString()),
    bet_label: "",
    bookmaker: "",
    outcome_label: "",
    odds: 2,
    implied_probability: 50,
    estimated_probability: 55,
    ev: 0,
    bankroll_pct: 1,
    status: "pending",
    analysis_text: "",
  };
}


/** Formulário de criação/edição de oportunidade de valor — mesma tela para os dois casos (`idParam` presente = edição). Prob. implícita/EV/% de banca são recalculados automaticamente a partir da odd e da probabilidade estimada (mas continuam editáveis manualmente, para quando a análise já vem com um número próprio). */
export default function AdminOddsForm() {
  const { id: idParam } = useParams<{ id: string }>();
  const editando = Boolean(idParam);
  const navigate = useNavigate();

  const { data: existente, isLoading: carregandoExistente } = useBettingOpportunity(idParam);
  const { data: partidasRecentes } = useRecentMatchesForSelect();
  const criar = useCreateOpportunity();
  const atualizar = useUpdateOpportunity();

  const [form, setForm] = useState<BettingOpportunityFormInput>(valorInicial);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    if (!existente) return;
    setForm({
      match: existente.match,
      home_team: existente.home_team,
      away_team: existente.away_team,
      competition: existente.competition,
      match_date: existente.match_date ? paraDatetimeLocal(existente.match_date) : paraDatetimeLocal(new Date().toISOString()),
      bet_label: existente.bet_label,
      bookmaker: existente.bookmaker ?? "",
      outcome_label: existente.outcome_label ?? "",
      odds: Number(existente.odds),
      implied_probability: Number(existente.implied_probability),
      estimated_probability: Number(existente.estimated_probability),
      ev: Number(existente.ev),
      bankroll_pct: Number(existente.bankroll_pct),
      status: existente.status,
      analysis_text: existente.analysis_text,
    });
  }, [existente]);

  function atualizarCampo<K extends keyof BettingOpportunityFormInput>(campo: K, valor: BettingOpportunityFormInput[K]) {
    setForm((f) => ({ ...f, [campo]: valor }));
  }

  function aoMudarOddOuProbEstimada(odds: number, probEstimada: number) {
    const { impliedProbability, ev, bankrollSugerido } = recalcularMetricasDeOdd(odds, probEstimada);
    setForm((f) => ({
      ...f,
      odds,
      estimated_probability: probEstimada,
      implied_probability: impliedProbability,
      ev,
      bankroll_pct: Number(bankrollSugerido.toFixed(1)),
    }));
  }

  function aoSelecionarPartida(matchId: string) {
    if (!matchId) {
      atualizarCampo("match", null);
      return;
    }
    const partida = (partidasRecentes ?? []).find((m) => m.id === matchId);
    setForm((f) => ({
      ...f,
      match: matchId,
      home_team: partida?.home_team_name ?? f.home_team,
      away_team: partida?.away_team_name ?? f.away_team,
      competition: partida?.competition_name || f.competition,
      match_date: partida ? paraDatetimeLocal(partida.date) : f.match_date,
    }));
  }

  async function aoSubmeter(e: React.FormEvent) {
    e.preventDefault();
    setErro(null);

    const payload: BettingOpportunityFormInput = {
      ...form,
      match_date: new Date(form.match_date).toISOString(),
    };

    try {
      if (editando && idParam) {
        await atualizar.mutateAsync({ id: idParam, input: payload });
      } else {
        await criar.mutateAsync(payload);
      }
      navigate("/admin/odds");
    } catch (err) {
      const detalhe = (err as { response?: { data?: Record<string, unknown> } })?.response?.data;
      setErro(detalhe ? JSON.stringify(detalhe) : "Não foi possível salvar a oportunidade.");
    }
  }

  if (editando && carregandoExistente) return <LoadingState />;
  if (editando && !carregandoExistente && !existente) return <EmptyState title="Oportunidade não encontrada" />;

  const salvando = criar.isPending || atualizar.isPending;

  return (
    <div className="mx-auto max-w-2xl">
      <div className="mb-6 flex items-center justify-between">
        <div>
          <h2 className="font-serif text-2xl font-bold text-stone-900">{editando ? "Editar Oportunidade" : "Nova Oportunidade"}</h2>
          <p className="text-sm text-stone-500">{editando ? form.bet_label : "Preencha os campos para publicar em Odds."}</p>
        </div>
        <Link to="/admin/odds" className="text-sm font-semibold text-stone-500 hover:text-stone-900">
          ← Voltar
        </Link>
      </div>

      <form onSubmit={aoSubmeter} className="space-y-5">
        <div>
          <label className={classeLabel}>Vincular a uma partida do catálogo (opcional)</label>
          <select className={classeInput} value={form.match ?? ""} onChange={(e) => aoSelecionarPartida(e.target.value)}>
            <option value="">— Nenhuma (preencher times manualmente) —</option>
            {(partidasRecentes ?? []).map((m) => (
              <option key={m.id} value={m.id}>
                {m.home_team_name} vs {m.away_team_name} — {new Date(m.date).toLocaleDateString("pt-BR")}
              </option>
            ))}
          </select>
        </div>

        <div className="grid gap-5 sm:grid-cols-2">
          <div>
            <label className={classeLabel}>Time da casa</label>
            <input required className={classeInput} value={form.home_team} onChange={(e) => atualizarCampo("home_team", e.target.value)} />
          </div>
          <div>
            <label className={classeLabel}>Time visitante</label>
            <input required className={classeInput} value={form.away_team} onChange={(e) => atualizarCampo("away_team", e.target.value)} />
          </div>
        </div>

        <div className="grid gap-5 sm:grid-cols-2">
          <div>
            <label className={classeLabel}>Competição</label>
            <input className={classeInput} value={form.competition} onChange={(e) => atualizarCampo("competition", e.target.value)} />
          </div>
          <div>
            <label className={classeLabel}>Data da partida</label>
            <input
              type="datetime-local"
              className={classeInput}
              value={form.match_date}
              onChange={(e) => atualizarCampo("match_date", e.target.value)}
            />
          </div>
        </div>

        <div>
          <label className={classeLabel}>Aposta sugerida</label>
          <input
            required
            placeholder="Ex.: Flamengo vence"
            className={classeInput}
            value={form.bet_label}
            onChange={(e) => atualizarCampo("bet_label", e.target.value)}
          />
        </div>

        <div className="grid gap-5 sm:grid-cols-2">
          <div>
            <label className={classeLabel}>Casa de apostas</label>
            <input className={classeInput} value={form.bookmaker} onChange={(e) => atualizarCampo("bookmaker", e.target.value)} />
          </div>
          <div>
            <label className={classeLabel}>Seleção do mercado</label>
            <input
              placeholder="Ex.: Casa, Over 2.5"
              className={classeInput}
              value={form.outcome_label}
              onChange={(e) => atualizarCampo("outcome_label", e.target.value)}
            />
          </div>
        </div>

        <div className="border border-stone-200 p-4">
          <p className="mb-3 text-[11px] font-bold tracking-wide text-stone-500 uppercase">
            Odd e probabilidade estimada — prob. implícita, EV e % de banca (meio-Kelly) são recalculados automaticamente
          </p>
          <div className="grid gap-5 sm:grid-cols-2">
            <div>
              <label className={classeLabel}>Odd oferecida</label>
              <input
                required
                type="number"
                step="0.01"
                min={1.01}
                className={classeInput}
                value={form.odds}
                onChange={(e) => aoMudarOddOuProbEstimada(Number(e.target.value), form.estimated_probability)}
              />
            </div>
            <div>
              <label className={classeLabel}>Probabilidade estimada (%)</label>
              <input
                required
                type="number"
                step="0.1"
                min={0}
                max={100}
                className={classeInput}
                value={form.estimated_probability}
                onChange={(e) => aoMudarOddOuProbEstimada(form.odds, Number(e.target.value))}
              />
            </div>
          </div>
          <div className="mt-4 grid grid-cols-3 gap-4 border-t border-stone-100 pt-4 text-center">
            <div>
              <p className="font-mono text-lg font-bold text-stone-900">{form.implied_probability.toFixed(1)}%</p>
              <p className="text-[10px] tracking-wider text-stone-400 uppercase">Prob. Implícita</p>
            </div>
            <div>
              <p className={`font-mono text-lg font-bold ${form.ev >= 0 ? "text-emerald-700" : "text-red-700"}`}>
                {form.ev > 0 ? "+" : ""}
                {form.ev.toFixed(1)}%
              </p>
              <p className="text-[10px] tracking-wider text-stone-400 uppercase">EV</p>
            </div>
            <div>
              <input
                type="number"
                step="0.1"
                min={0}
                max={100}
                className="w-full border-0 bg-transparent text-center font-mono text-lg font-bold text-stone-900 focus:outline-none"
                value={form.bankroll_pct}
                onChange={(e) => atualizarCampo("bankroll_pct", Number(e.target.value))}
              />
              <p className="text-[10px] tracking-wider text-stone-400 uppercase">% Banca (sugestão: meio-Kelly)</p>
            </div>
          </div>
        </div>

        <div>
          <label className={classeLabel}>Status</label>
          <select
            className={classeInput}
            value={form.status}
            onChange={(e) => atualizarCampo("status", e.target.value as BettingOpportunityStatus)}
          >
            {STATUSES.map((s) => (
              <option key={s.id} value={s.id}>{s.label}</option>
            ))}
          </select>
        </div>

        <div>
          <label className={classeLabel}>Análise (opcional, aparece expansível no card)</label>
          <textarea
            className={classeInput}
            rows={5}
            value={form.analysis_text}
            onChange={(e) => atualizarCampo("analysis_text", e.target.value)}
          />
        </div>

        {erro && <p className="border border-red-300 bg-red-50 p-3 text-xs text-red-700">{erro}</p>}

        <div className="flex items-center gap-3 border-t border-stone-200 pt-5">
          <button
            type="submit"
            disabled={salvando}
            className="bg-stone-900 px-5 py-2.5 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50"
          >
            {salvando ? "Salvando..." : editando ? "Salvar alterações" : "Criar oportunidade"}
          </button>
          <Link to="/admin/odds" className="text-sm font-semibold text-stone-500 hover:text-stone-900">
            Cancelar
          </Link>
        </div>
      </form>
    </div>
  );
}
