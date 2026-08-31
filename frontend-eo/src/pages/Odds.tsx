import { AlertTriangle, CalendarDays, ChevronLeft, ChevronRight, Info } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { OddsCard } from "@/components/odds/OddsCard";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useBettingOpportunities } from "@/hooks/useOdds";

function formatarDataExibicao(dataISO: string): string {
  const d = new Date(`${dataISO}T12:00:00`);
  return d.toLocaleDateString("pt-BR", { weekday: "long", day: "2-digit", month: "long" });
}

/** Chave "YYYY-MM-DD" da data da partida — cai para `created_at` quando a oportunidade não tem `match_date` (aposta sem partida vinculada no catálogo). */
function chaveDia(opp: { match_date: string | null; created_at: string }): string {
  return (opp.match_date ?? opp.created_at).slice(0, 10);
}

/** Página Odds — réplica de design do site anterior (navegação por data + filtro de competição + grade de cards de oportunidade), adaptada à API nova: como o backend não expõe um endpoint de "datas disponíveis", a lista de dias é derivada no cliente a partir das oportunidades já carregadas. */
export default function Odds() {
  const { data: opportunities, isLoading } = useBettingOpportunities();

  const dates = useMemo(() => {
    if (!opportunities) return [];
    return Array.from(new Set(opportunities.map(chaveDia))).sort();
  }, [opportunities]);

  const [selectedDate, setSelectedDate] = useState("");
  const [selectedComp, setSelectedComp] = useState("Todas");

  useEffect(() => {
    if (dates.length === 0 || selectedDate) return;
    const hoje = new Date().toISOString().slice(0, 10);
    setSelectedDate(dates.find((d) => d >= hoje) ?? dates[dates.length - 1]);
  }, [dates, selectedDate]);

  const doDia = useMemo(
    () => (opportunities ?? []).filter((o) => chaveDia(o) === selectedDate),
    [opportunities, selectedDate],
  );

  const competitions = useMemo(
    () => ["Todas", ...Array.from(new Set(doDia.map((o) => o.competition).filter(Boolean)))],
    [doDia],
  );

  const filtradas = selectedComp === "Todas" ? doDia : doDia.filter((o) => o.competition === selectedComp);

  const dateIdx = dates.indexOf(selectedDate);
  const podeAnterior = dateIdx > 0;
  const podeProxima = dateIdx >= 0 && dateIdx < dates.length - 1;

  if (isLoading) return <LoadingState />;

  return (
    <div>
      <div className="mb-8 space-y-2 border border-stone-300 bg-stone-50 p-4">
        <div className="flex items-start gap-3">
          <Info size={18} className="mt-0.5 shrink-0 text-stone-500" />
          <div className="space-y-1.5">
            <p className="text-sm leading-relaxed font-semibold text-stone-700">
              Conteúdo analítico e educativo — não constitui recomendação de apostas
            </p>
            <p className="text-xs leading-relaxed text-stone-500">
              As probabilidades e análises apresentadas nesta seção são geradas por modelos estatísticos com finalidade
              exclusivamente informativa e educacional. Nenhum conteúdo desta página deve ser interpretado como
              aconselhamento financeiro, recomendação de investimento ou incentivo à prática de apostas. O EntreOdds não é
              uma casa de apostas e não realiza intermediação de qualquer tipo de aposta.
            </p>
            <p className="text-xs leading-relaxed text-stone-500">
              O valor esperado (EV) positivo indica apenas uma assimetria teórica entre o modelo e o mercado — não garante
              rentabilidade real. Resultados passados não são garantia de resultados futuros.
            </p>
          </div>
        </div>
      </div>

      {dates.length > 0 && (
        <div className="mb-6 flex items-center gap-3 border-b border-stone-200 pb-4">
          <CalendarDays size={16} className="shrink-0 text-stone-400" />
          <button
            onClick={() => setSelectedDate(dates[dateIdx - 1])}
            disabled={!podeAnterior}
            className="border border-stone-300 p-1.5 text-stone-600 transition-colors hover:bg-stone-100 disabled:opacity-30"
          >
            <ChevronLeft size={14} />
          </button>
          <span className="min-w-48 text-center text-sm font-semibold text-stone-900 capitalize">
            {selectedDate ? formatarDataExibicao(selectedDate) : "—"}
          </span>
          <button
            onClick={() => setSelectedDate(dates[dateIdx + 1])}
            disabled={!podeProxima}
            className="border border-stone-300 p-1.5 text-stone-600 transition-colors hover:bg-stone-100 disabled:opacity-30"
          >
            <ChevronRight size={14} />
          </button>
          <div className="ml-2 flex items-center gap-1 overflow-x-auto">
            {dates.map((d) => (
              <button
                key={d}
                onClick={() => setSelectedDate(d)}
                className={`shrink-0 border px-2 py-1 text-[10px] font-semibold transition-colors ${
                  d === selectedDate
                    ? "border-stone-900 bg-stone-900 text-paper"
                    : "border-stone-200 text-stone-500 hover:border-stone-400"
                }`}
              >
                {new Date(`${d}T12:00:00`).toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit" })}
              </button>
            ))}
          </div>
        </div>
      )}

      {competitions.length > 1 && (
        <div className="mb-8 flex flex-wrap gap-2">
          {competitions.map((comp) => (
            <button
              key={comp}
              onClick={() => setSelectedComp(comp)}
              className={`border px-3 py-1.5 text-xs font-semibold tracking-wider uppercase transition-colors ${
                selectedComp === comp
                  ? "border-stone-900 bg-stone-900 text-paper"
                  : "border-stone-300 bg-transparent text-stone-600 hover:border-stone-500"
              }`}
            >
              {comp}
            </button>
          ))}
        </div>
      )}

      {filtradas.length === 0 && (
        <div className="mb-10">
          <EmptyState
            icon={CalendarDays}
            title={dates.length === 0 ? "Nenhuma oportunidade publicada" : "Sem oportunidades para esta data"}
            description={
              dates.length === 0
                ? "Assim que oportunidades de valor forem cadastradas, elas aparecem aqui."
                : "Navegue entre as datas ou o filtro de competição acima."
            }
          />
        </div>
      )}

      {filtradas.length > 0 && (
        <div className="mb-10">
          <h3 className="mb-4 border-b border-stone-200 pb-2 font-serif text-lg font-bold text-stone-900">
            Oportunidades de Valor
          </h3>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
            {filtradas.map((opp) => (
              <OddsCard key={opp.id} opportunity={opp} />
            ))}
          </div>
        </div>
      )}

      <div className="mb-10 grid grid-cols-1 gap-6 md:grid-cols-3">
        <div className="border border-stone-300 p-5">
          <h4 className="mb-2 font-serif text-base font-bold text-stone-900">Como Ler Odds</h4>
          <p className="text-sm leading-relaxed text-stone-600">
            Odds representam a relação entre risco e retorno. Odds de 2.00 significa que o mercado estima 50% de chance de
            ocorrência. Quanto menor a odd, maior a probabilidade implícita.
          </p>
        </div>
        <div className="border border-stone-300 p-5">
          <h4 className="mb-2 font-serif text-base font-bold text-stone-900">Valor Esperado (EV)</h4>
          <p className="text-sm leading-relaxed text-stone-600">
            EV mede a diferença entre a probabilidade real estimada e a probabilidade implícita do mercado. EV positivo
            indica que a odd oferecida é superior ao valor justo calculado.
          </p>
        </div>
        <div className="border border-stone-300 p-5">
          <h4 className="mb-2 font-serif text-base font-bold text-stone-900">% da Banca</h4>
          <p className="text-sm leading-relaxed text-stone-600">
            O percentual recomendado da banca indica quanto alocar nesta aposta com base no Critério de Kelly e no nível de
            confiança da estimativa.
          </p>
        </div>
      </div>

      <div className="flex items-start gap-3 border border-amber-300 bg-amber-50 p-4">
        <AlertTriangle size={18} className="mt-0.5 shrink-0 text-amber-700" />
        <div className="space-y-1.5">
          <p className="text-sm leading-snug font-semibold text-amber-900">Aviso legal e de responsabilidade</p>
          <p className="text-xs leading-relaxed text-amber-800">
            O EntreOdds não incentiva nem promove apostas. O conteúdo desta página tem caráter estritamente analítico e é
            destinado a maiores de 18 anos. Apostas esportivas são proibidas para menores de idade e envolvem risco de
            perda financeira. Jogue com responsabilidade. Se você ou alguém que conhece tem problemas com jogo, busque
            ajuda.
          </p>
          <p className="text-[10px] leading-relaxed text-amber-700">
            Este conteúdo é produzido no Brasil e respeita a legislação vigente (Lei nº 14.790/2023). Nenhuma informação
            aqui constitui oferta, captação ou intermediação de apostas.
          </p>
        </div>
      </div>
    </div>
  );
}
