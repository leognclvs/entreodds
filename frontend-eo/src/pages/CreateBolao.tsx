import { AlertCircle } from "lucide-react";
import { useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";

import { useAuth } from "@/hooks/useAuth";
import { useMySubscription } from "@/hooks/useBilling";
import { useCreateBolao } from "@/hooks/useBoloes";
import { useCompetitions, useCompetitionSeasons } from "@/hooks/useCatalog";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";

const HOJE = new Date().toISOString().slice(0, 16);

export default function CreateBolao() {
  const navigate = useNavigate();
  const { isAuthenticated, isLoading: carregandoAuth } = useAuth();
  const assinatura = useMySubscription();

  const [competitionId, setCompetitionId] = useState("");
  const [seasonId, setSeasonId] = useState("");
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [startDate, setStartDate] = useState(HOJE);
  const [endDate, setEndDate] = useState("");
  const [initialFichas, setInitialFichas] = useState(1000);

  const { data: competicoes } = useCompetitions();
  const { data: temporadas } = useCompetitionSeasons(competitionId || undefined);
  const criar = useCreateBolao();

  if (carregandoAuth) return null;
  if (!isAuthenticated) return <Navigate to="/entrar" replace />;

  const podeAssinar = assinatura.data?.status === "active";

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!name.trim() || !startDate || !endDate) return;
    const competicaoSelecionada = (competicoes ?? []).find((c) => c.id === competitionId);
    criar.mutate(
      {
        name: name.trim(),
        description: description.trim(),
        competition: competicaoSelecionada?.name ?? "",
        season: seasonId || null,
        start_date: new Date(startDate).toISOString(),
        end_date: new Date(endDate).toISOString(),
        initial_fichas: initialFichas,
      },
      { onSuccess: (bolao) => navigate(`/bolao/${bolao.id}`) },
    );
  }

  return (
    <div className="mx-auto max-w-xl">
      <h1 className="font-serif text-2xl font-bold text-stone-900">Criar Bolão</h1>
      <p className="mt-1 text-sm text-stone-500">
        Monte uma "sala" de palpites com fichas virtuais para uma competição real.
      </p>

      {!podeAssinar && (
        <div className="mt-4 flex items-start gap-2 border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
          <AlertCircle className="mt-0.5 h-3.5 w-3.5 flex-shrink-0" />
          <span>
            Criar bolões é um benefício da assinatura Premium (ou do time administrativo). Sua conta pode não ter
            permissão — o envio abaixo confirma na hora.
          </span>
        </div>
      )}

      <form onSubmit={handleSubmit} className="mt-6 space-y-5">
        <div>
          <label className={classeLabel}>Nome do bolão</label>
          <input className={classeInput} value={name} onChange={(e) => setName(e.target.value)} placeholder="Ex.: Bolão Brasileirão — Rodada 20" required />
        </div>

        <div>
          <label className={classeLabel}>Descrição (opcional)</label>
          <textarea className={classeInput} rows={3} value={description} onChange={(e) => setDescription(e.target.value)} />
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label className={classeLabel}>Competição</label>
            <select className={classeInput} value={competitionId} onChange={(e) => { setCompetitionId(e.target.value); setSeasonId(""); }}>
              <option value="">Selecione...</option>
              {(competicoes ?? []).map((c) => (
                <option key={c.id} value={c.id}>{c.name}</option>
              ))}
            </select>
          </div>
          <div>
            <label className={classeLabel}>Temporada (opcional)</label>
            <select className={classeInput} value={seasonId} onChange={(e) => setSeasonId(e.target.value)} disabled={!competitionId}>
              <option value="">Sem vínculo</option>
              {(temporadas ?? []).map((s) => (
                <option key={s.id} value={s.id}>{s.name}</option>
              ))}
            </select>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label className={classeLabel}>Início</label>
            <input type="datetime-local" className={classeInput} value={startDate} onChange={(e) => setStartDate(e.target.value)} required />
          </div>
          <div>
            <label className={classeLabel}>Fim</label>
            <input type="datetime-local" className={classeInput} value={endDate} onChange={(e) => setEndDate(e.target.value)} required />
          </div>
        </div>

        <div>
          <label className={classeLabel}>Fichas iniciais por participante</label>
          <input type="number" min={1} className={classeInput} value={initialFichas} onChange={(e) => setInitialFichas(Number(e.target.value))} />
        </div>

        {criar.isError && (
          <div className="flex items-center gap-2 border border-red-200 bg-red-50 px-3 py-2 text-xs font-medium text-red-600">
            <AlertCircle className="h-3.5 w-3.5 flex-shrink-0" /> Não foi possível criar o bolão — confira se sua conta tem permissão.
          </div>
        )}

        <button
          type="submit"
          disabled={criar.isPending}
          className="bg-stone-900 px-5 py-2.5 text-sm font-semibold text-paper hover:bg-stone-700 disabled:opacity-50"
        >
          {criar.isPending ? "Criando..." : "Criar bolão"}
        </button>
      </form>
    </div>
  );
}
