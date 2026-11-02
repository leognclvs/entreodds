import { clsx } from "clsx";
import { AlertTriangle, CheckCircle2, Clock, Loader2, XCircle } from "lucide-react";
import type { SofaStatus } from "@/hooks/useSofascore";

type Run = NonNullable<SofaStatus["leagues"][number]["last_run"]>;
type Catalog = SofaStatus["leagues"][number]["catalog"];

const STATUS = {
  pending: { label: "Na fila", tone: "text-stone-600 bg-stone-100", Icon: Clock },
  running: { label: "Coletando", tone: "text-blue-700 bg-blue-50", Icon: Loader2 },
  success: { label: "Concluída", tone: "text-emerald-700 bg-emerald-50", Icon: CheckCircle2 },
  partial: { label: "Parcial", tone: "text-amber-700 bg-amber-50", Icon: AlertTriangle },
  failed: { label: "Falhou", tone: "text-red-700 bg-red-50", Icon: XCircle },
} as const;

const NOMES: Record<string, string> = {
  classificacao: "Classificação", artilharia: "Artilharia", calendario_e_resultados: "Calendário e resultados",
  rodadas: "Rodadas", partidas: "Partidas", detalhes_partidas: "Detalhes das partidas", estatisticas: "Estatísticas",
  escalacoes: "Escalações", incidentes: "Incidentes", finalizacoes: "Finalizações", posicoes_medias: "Posições médias",
  momentum: "Momentum", mapas_calor: "Mapas de calor", confrontos: "Confrontos diretos", times: "Times", elencos: "Elencos",
  jogadores: "Jogadores", titulos: "Títulos", mata_mata: "Mata-mata", catalogo: "Catálogo", documentos_oficiais: "Documentos oficiais",
  historico_completo: "Histórico completo", transferencias_times: "Transferências (times)", transferencias_jogadores: "Transferências (jogadores)",
  resumo_anual_jogadores: "Resumo anual (jogadores)", paginas_completas: "Páginas completas",
};
const nome = (chave: string) => NOMES[chave] ?? chave.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase());

/** Traduz o erro técnico (curl/HTTP) para algo que dá para agir em cima. */
function explicar(detalhe: string): string {
  if (/curl: \((28|7|35|56)\)|timed out|Failed to connect|Connection (timed|reset)/i.test(detalhe)) return "Falha de conexão com o Sofascore (timeout)";
  if (/403|429|bloque|captcha|verifica/i.test(detalhe)) return "Sofascore bloqueou a coleta (403/CAPTCHA)";
  if (/fora das ligas|fora do escopo|não corresponde/i.test(detalhe)) return "Recurso fora do escopo autorizado";
  if (/n[ãa]o informou|ainda n[ãa]o foi coletado/i.test(detalhe)) return "Dado ainda não publicado pela fonte";
  return detalhe.length > 90 ? `${detalhe.slice(0, 90)}…` : detalhe;
}

/** Estimativa pelo ritmo médio desde o início; só aparece depois de uma amostra mínima. */
function restante(run: Run): string | null {
  if (run.status !== "running" || !run.started_at || run.total <= run.progress) return null;
  const decorrido = (Date.now() - new Date(run.started_at).getTime()) / 1000;
  if (run.progress < 10 || decorrido < 30) return "calculando…";
  const segundos = ((run.total - run.progress) / run.progress) * decorrido;
  if (segundos < 90) return "menos de 2 min";
  const minutos = Math.round(segundos / 60);
  if (minutos < 90) return `≈ ${minutos} min`;
  return `≈ ${Math.floor(minutos / 60)} h ${String(minutos % 60).padStart(2, "0")} min`;
}

const dataCurta = (iso: string | null) => (iso ? new Date(iso).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" }) : "—");

export function SyncRunSummary({ run, catalogo, onBaixar }: { run: Run; catalogo?: Catalog; onBaixar: () => void }) {
  const status = STATUS[run.status];
  const categorias = Object.entries(run.coverage)
    .filter(([chave, v]) => chave !== "paginas" && ((v.collected ?? 0) + (v.unavailable ?? 0)) > 0)
    .map(([chave, v]) => ({ chave, ok: v.collected ?? 0, falha: v.unavailable ?? 0, detalhe: v.detail ?? "" }))
    .sort((a, b) => Number(b.falha > 0) - Number(a.falha > 0) || a.chave.localeCompare(b.chave));
  const comFalha = categorias.filter((c) => c.falha > 0);
  const totalFalhas = comFalha.reduce((soma, c) => soma + c.falha, 0);
  // Mesma causa em várias categorias vira uma linha só.
  const causas = new Map<string, { recursos: number; categorias: string[]; bruto: string }>();
  for (const c of comFalha) {
    const motivo = explicar(c.detalhe || "Motivo não informado");
    const item = causas.get(motivo) ?? { recursos: 0, categorias: [], bruto: c.detalhe };
    item.recursos += c.falha;
    item.categorias.push(nome(c.chave));
    causas.set(motivo, item);
  }
  const falta = restante(run);
  const pct = run.total > 0 ? Math.min(100, Math.round((run.progress / run.total) * 100)) : 0;

  return (
    <div className="space-y-3 text-xs text-stone-600">
      {catalogo && (
        <p className="flex flex-wrap gap-x-3 gap-y-1">
          <span><strong className="text-stone-900">{catalogo.teams}</strong> times</span>
          <span><strong className="text-stone-900">{catalogo.players}</strong> jogadores</span>
          <span><strong className="text-stone-900">{catalogo.matches}</strong> partidas</span>
          {catalogo.admin_url && <a className="underline" href={catalogo.admin_url} target="_blank" rel="noreferrer">Django Admin</a>}
        </p>
      )}

      <div>
        <div className="flex items-center justify-between gap-2">
          <span className={clsx("inline-flex items-center gap-1.5 rounded-sm px-2 py-0.5 font-semibold", status.tone)}>
            <status.Icon className={clsx("h-3.5 w-3.5", run.status === "running" && "animate-spin")} /> {status.label}
          </span>
          <span className="text-stone-400">{dataCurta(run.finished_at || run.created_at)}</span>
        </div>
        <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-stone-200" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
          <div className={clsx("h-full", run.status === "failed" ? "bg-red-500" : run.status === "partial" ? "bg-amber-500" : "bg-emerald-600")} style={{ width: `${run.status === "running" ? pct : 100}%` }} />
        </div>
        <p className="mt-1 text-stone-500">
          {run.progress.toLocaleString("pt-BR")} de {run.total.toLocaleString("pt-BR")} recursos
          {totalFalhas > 0 && <> · <span className="font-semibold text-amber-700">{totalFalhas} com falha</span></>}
        </p>
        {run.status === "running" && (
          <p className="mt-0.5 font-semibold text-stone-800">
            {pct}% concluído{falta && <> · faltam {falta}</>}
          </p>
        )}
        {run.status === "running" && run.current && <p className="mt-0.5 break-all font-mono text-[10px] text-stone-400">{run.current}</p>}
      </div>

      {run.error && <p className="rounded-sm bg-red-50 px-2 py-1.5 text-red-700">{explicar(run.error)}</p>}

      {causas.size > 0 && (
        <div className="rounded-sm bg-amber-50 px-2 py-1.5 text-amber-800">
          {[...causas.entries()].map(([motivo, c]) => (
            <p key={motivo}>
              <strong>{motivo}</strong> — {c.recursos} {c.recursos === 1 ? "recurso" : "recursos"} em {c.categorias.join(", ")}.
            </p>
          ))}
          <p className="mt-1 text-[11px] text-amber-700">Rodar a coleta de novo costuma resolver falhas de conexão.</p>
        </div>
      )}

      {categorias.length > 0 && (
        <details className="group">
          <summary className="cursor-pointer select-none font-semibold text-stone-700 hover:text-stone-900">
            Cobertura por categoria <span className="font-normal text-stone-400">({categorias.length})</span>
          </summary>
          <ul className="mt-2 space-y-1.5">
            {categorias.map((c) => {
              const total = c.ok + c.falha;
              return (
                <li key={c.chave} title={c.falha > 0 ? c.detalhe : undefined}>
                  <div className="flex items-baseline justify-between gap-2">
                    <span className={clsx(c.falha > 0 ? "font-semibold text-stone-800" : "text-stone-600")}>{nome(c.chave)}</span>
                    <span className="tabular-nums text-stone-500">
                      {c.ok}
                      {c.falha > 0 && <span className="text-amber-700"> · {c.falha} falha{c.falha > 1 ? "s" : ""}</span>}
                    </span>
                  </div>
                  <div className="mt-0.5 flex h-1 overflow-hidden rounded-full bg-stone-200">
                    <div className="bg-emerald-600" style={{ width: `${(c.ok / total) * 100}%` }} />
                    <div className="bg-amber-500" style={{ width: `${(c.falha / total) * 100}%` }} />
                  </div>
                  {c.falha === 0 && c.detalhe && <p className="mt-0.5 text-[11px] text-stone-400">{c.detalhe}</p>}
                </li>
              );
            })}
          </ul>
          {comFalha.length > 0 && (
            <details className="mt-2">
              <summary className="cursor-pointer text-[11px] text-stone-400 hover:text-stone-600">Mensagem técnica do erro</summary>
              <p className="mt-1 break-all font-mono text-[10px] text-stone-400">{[...new Set(comFalha.map((c) => c.detalhe).filter(Boolean))].join("\n")}</p>
            </details>
          )}
          <button type="button" className="mt-2 underline hover:text-stone-900" onClick={onBaixar}>Baixar dados completos (JSON)</button>
        </details>
      )}
    </div>
  );
}
