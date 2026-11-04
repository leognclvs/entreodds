import { clsx } from "clsx";
import { legacyGamesEnabled } from "@/config/productFeatures";
import { ChevronDown, ChevronRight, Plus, Trash2 } from "lucide-react";
import { useState } from "react";

import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import {
  useAdminDivisoes,
  useAdminRecompensas,
  useCreateDivisao,
  useCreateDivisaoConfig,
  useCreateRecompensa,
  useDeleteDivisao,
  useDeleteRecompensa,
  useLigaConfigGlobal,
  useUpdateDivisao,
  useUpdateDivisaoConfig,
  useUpdateLigaConfigGlobal,
} from "@/hooks/useLiga";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";
import type { LigaDivisaoComConfig, LigaDivisaoConfig, LigaNivel } from "@/types/liga";

const NIVEL_LABEL: Record<LigaNivel, string> = {
  bairro: "Domicílio",
  cidade: "Microrregião",
  regional: "Regional",
  estadual: "Estadual",
  nacional: "Nacional",
};
const NIVEIS: LigaNivel[] = ["bairro", "cidade", "regional", "estadual", "nacional"];

const CRITERIOS_DISPONIVEIS = [
  { key: "pontos", label: "Pontos" },
  { key: "vitorias", label: "Vitórias" },
  { key: "total_previsoes", label: "Total de palpites" },
];

type ConfigValores = Omit<LigaDivisaoConfig, "id" | "divisao">;

const CONFIG_PADRAO: ConfigValores = {
  max_participantes_por_grupo: 20,
  min_participantes_para_abrir_grupo: 6,
  vagas_promocao: 2,
  vagas_rebaixamento: 2,
  rebaixa_para_origem: false,
  rebaixa_origem_apenas_fim_temporada: true,
  criterio_desempate: ["pontos", "vitorias", "total_previsoes"],
};

function MensagemErro({ erro }: { erro: string | null }) {
  if (!erro) return null;
  return <p className="mt-2 border border-red-300 bg-red-50 p-2 text-xs text-red-700">{erro}</p>;
}

function extrairErro(err: unknown): string {
  const detalhe = (err as { response?: { data?: unknown; status?: number } })?.response;
  if (detalhe?.status === 404) {
    return "Endpoint não encontrado (404) — o backend publicado ainda não tem essa rota. Precisa fazer o deploy da versão mais recente.";
  }
  if (detalhe?.data && typeof detalhe.data === "object") {
    return Object.values(detalhe.data as Record<string, unknown>).flat().join(" ");
  }
  return "Não foi possível salvar. Tente de novo.";
}

/** Campos de config (grupo/vagas/desempate) reaproveitados tanto no formulário de nível quanto no override por divisão. */
function CamposConfig({
  valores, onChange,
}: {
  valores: ConfigValores;
  onChange: (v: ConfigValores) => void;
}) {
  function toggleCriterio(key: string) {
    const atual = valores.criterio_desempate;
    onChange({ ...valores, criterio_desempate: atual.includes(key) ? atual.filter((x) => x !== key) : [...atual, key] });
  }

  return (
    <div>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div>
          <label className={classeLabel}>Máx. por grupo</label>
          <input
            type="number" min={2} className={classeInput} value={valores.max_participantes_por_grupo}
            onChange={(e) => onChange({ ...valores, max_participantes_por_grupo: Number(e.target.value) })}
          />
        </div>
        <div>
          <label className={classeLabel}>Mín. p/ abrir sem bots</label>
          <input
            type="number" min={1} className={classeInput} value={valores.min_participantes_para_abrir_grupo}
            onChange={(e) => onChange({ ...valores, min_participantes_para_abrir_grupo: Number(e.target.value) })}
          />
        </div>
        <div>
          <label className={classeLabel}>Vagas de promoção</label>
          <input
            type="number" min={0} className={classeInput} value={valores.vagas_promocao}
            onChange={(e) => onChange({ ...valores, vagas_promocao: Number(e.target.value) })}
          />
        </div>
        <div>
          <label className={classeLabel}>Vagas de rebaixamento</label>
          <input
            type="number" min={0} className={classeInput} value={valores.vagas_rebaixamento}
            onChange={(e) => onChange({ ...valores, vagas_rebaixamento: Number(e.target.value) })}
          />
        </div>
      </div>

      <label className="mt-3 flex items-center gap-2 text-sm text-stone-700">
        <input
          type="checkbox" className="h-4 w-4 accent-stone-900" checked={valores.rebaixa_para_origem}
          onChange={(e) => onChange({ ...valores, rebaixa_para_origem: e.target.checked })}
        />
        Ao rebaixar, manda direto pro domicílio de origem (pula níveis intermediários)
      </label>

      <div className="mt-3">
        <label className={classeLabel}>Critério de desempate (clique define a ordem de prioridade)</label>
        <div className="flex flex-wrap gap-2">
          {CRITERIOS_DISPONIVEIS.map((c) => {
            const posicao = valores.criterio_desempate.indexOf(c.key);
            return (
              <button
                type="button" key={c.key} onClick={() => toggleCriterio(c.key)}
                className={clsx(
                  "border px-2.5 py-1 text-xs font-semibold",
                  posicao >= 0 ? "border-stone-800 bg-stone-800 text-paper" : "border-stone-200 text-stone-500 hover:border-stone-400",
                )}
              >
                {posicao >= 0 ? `${posicao + 1}. ` : ""}{c.label}
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}

/** Recompensas (Tackle por faixa de posição) de UMA divisão. */
function RecompensasDaDivisao({ divisaoId }: { divisaoId: string }) {
  const { data: recompensas, isLoading } = useAdminRecompensas(divisaoId);
  const criar = useCreateRecompensa();
  const apagar = useDeleteRecompensa();
  const [erro, setErro] = useState<string | null>(null);

  const [posMin, setPosMin] = useState(1);
  const [posMax, setPosMax] = useState(1);
  const [tackle, setTackle] = useState(0);

  async function handleAdicionar(e: React.FormEvent) {
    e.preventDefault();
    setErro(null);
    try {
      await criar.mutateAsync({
        divisao: divisaoId, posicao_min: posMin, posicao_max: posMax,
        tackle_amount: tackle, gera_classificacao_continental: false, ativo: true,
      });
    } catch (err) {
      setErro(extrairErro(err));
    }
  }

  return (
    <div className="border-t border-stone-100 p-3">
      <p className="mb-2 text-[11px] font-bold tracking-wider text-stone-400 uppercase">Recompensas (Tackle)</p>
      {isLoading ? (
        <LoadingState label="" />
      ) : (
        <div className="mb-2 space-y-1">
          {(recompensas ?? []).length === 0 && <p className="text-xs text-stone-400 italic">Nenhuma recompensa cadastrada.</p>}
          {(recompensas ?? []).map((r) => (
            <div key={r.id} className="flex items-center justify-between text-sm">
              <span className="text-stone-600">
                Posições {r.posicao_min}–{r.posicao_max}: <strong className="text-stone-900">{r.tackle_amount} Tackle</strong>
                {r.gera_classificacao_continental && <span className="ml-1 text-amber-600">★</span>}
              </span>
              <button onClick={() => apagar.mutate({ id: r.id, divisao: divisaoId })} className="text-stone-400 hover:text-red-600" title="Apagar">
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
          ))}
        </div>
      )}
      <form onSubmit={handleAdicionar} className="flex flex-wrap items-end gap-2">
        <div>
          <label className={classeLabel}>Pos. mín.</label>
          <input type="number" min={1} className={`${classeInput} w-20 text-xs`} value={posMin} onChange={(e) => setPosMin(Number(e.target.value))} />
        </div>
        <div>
          <label className={classeLabel}>Pos. máx.</label>
          <input type="number" min={1} className={`${classeInput} w-20 text-xs`} value={posMax} onChange={(e) => setPosMax(Number(e.target.value))} />
        </div>
        <div>
          <label className={classeLabel}>Tackle</label>
          <input type="number" min={0} className={`${classeInput} w-24 text-xs`} value={tackle} onChange={(e) => setTackle(Number(e.target.value))} />
        </div>
        <button
          type="submit"
          disabled={criar.isPending}
          className="flex items-center gap-1 bg-stone-100 px-3 py-1.5 text-[11px] font-bold text-stone-700 uppercase hover:bg-stone-200 disabled:opacity-50"
        >
          <Plus className="h-3 w-3" /> Adicionar
        </button>
      </form>
      <MensagemErro erro={erro} />
    </div>
  );
}

/** UMA linha compacta de divisão — nome/ordem editáveis inline, badge de config, e um expansor pra override individual + recompensas (fica fechado por padrão, é exceção, não regra). */
function DivisaoRow({ divisao }: { divisao: LigaDivisaoComConfig }) {
  const atualizarDivisao = useUpdateDivisao();
  const apagarDivisao = useDeleteDivisao();
  const criarConfig = useCreateDivisaoConfig();
  const atualizarConfig = useUpdateDivisaoConfig();

  const [expandido, setExpandido] = useState(false);
  const [nome, setNome] = useState(divisao.nome);
  const [ordem, setOrdem] = useState(divisao.ordem);
  const [erroNome, setErroNome] = useState<string | null>(null);
  const [erroConfig, setErroConfig] = useState<string | null>(null);

  const cfg = divisao.config;
  const [valoresConfig, setValoresConfig] = useState<ConfigValores>(
    cfg ? { ...cfg, id: undefined, divisao: undefined } as unknown as ConfigValores : CONFIG_PADRAO,
  );

  async function handleSalvarNome(e: React.FormEvent) {
    e.preventDefault();
    setErroNome(null);
    try {
      await atualizarDivisao.mutateAsync({ id: divisao.id, input: { nome, ordem } });
    } catch (err) {
      setErroNome(extrairErro(err));
    }
  }

  async function handleSalvarConfigIndividual() {
    setErroConfig(null);
    try {
      if (cfg) await atualizarConfig.mutateAsync({ id: cfg.id, input: valoresConfig });
      else await criarConfig.mutateAsync({ divisao: divisao.id, ...valoresConfig });
    } catch (err) {
      setErroConfig(extrairErro(err));
    }
  }

  function handleApagar() {
    if (!window.confirm(`Apagar a classificação "${divisao.nome}"? Só é seguro se ela nunca teve grupo/usuário.`)) return;
    apagarDivisao.mutate(divisao.id);
  }

  const salvandoConfig = criarConfig.isPending || atualizarConfig.isPending;

  return (
    <div className="border-t border-stone-100">
      <div className="flex items-center gap-2 py-2">
        <button onClick={() => setExpandido((v) => !v)} className="shrink-0 text-stone-400 hover:text-stone-700">
          {expandido ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
        </button>
        <form onSubmit={handleSalvarNome} className="flex flex-1 flex-wrap items-center gap-1.5">
          <input className={`${classeInput} min-w-32 flex-1 py-1 text-sm`} value={nome} onChange={(e) => setNome(e.target.value)} />
          <input
            type="number" className={`${classeInput} w-14 py-1 text-sm`} value={ordem}
            onChange={(e) => setOrdem(Number(e.target.value))} title="Ordem de exibição"
          />
          <button type="submit" disabled={atualizarDivisao.isPending} className="text-[11px] font-bold text-stone-500 uppercase hover:text-stone-900 disabled:opacity-50">
            salvar
          </button>
        </form>
        <span
          className={clsx(
            "shrink-0 rounded-full px-2 py-0.5 text-[10px] font-bold uppercase",
            cfg ? "bg-emerald-100 text-emerald-700" : "bg-amber-100 text-amber-700",
          )}
        >
          {cfg ? "configurada" : "sem config"}
        </span>
        <button onClick={handleApagar} className="shrink-0 text-stone-400 hover:text-red-600" title="Apagar divisão">
          <Trash2 className="h-3.5 w-3.5" />
        </button>
      </div>
      <MensagemErro erro={erroNome} />

      {expandido && (
        <div className="space-y-3 pb-3 pl-6">
          <div>
            <p className="mb-2 text-[11px] font-bold tracking-wider text-stone-400 uppercase">
              Config individual (só se precisar destoar do resto do nível)
            </p>
            <CamposConfig valores={valoresConfig} onChange={setValoresConfig} />
            <button
              onClick={handleSalvarConfigIndividual}
              disabled={salvandoConfig}
              className="mt-3 border border-stone-300 px-3 py-1.5 text-[11px] font-bold text-stone-700 uppercase hover:bg-stone-100 disabled:opacity-50"
            >
              {salvandoConfig ? "Salvando..." : cfg ? "Salvar config desta divisão" : "Criar config desta divisão"}
            </button>
            <MensagemErro erro={erroConfig} />
          </div>
          {legacyGamesEnabled && <RecompensasDaDivisao divisaoId={divisao.id} />}
        </div>
      )}
    </div>
  );
}

/** Grupo de UM nível: config compartilhada (colapsada) + lista compacta das classificações dele. */
function NivelGroup({ nivel, divisoes }: { nivel: LigaNivel; divisoes: LigaDivisaoComConfig[] }) {
  return (
    <div className="mb-4 border border-stone-200 bg-white">
      <div className="px-3 py-2">
        <p className="text-sm font-bold text-stone-900">
          {NIVEL_LABEL[nivel]} <span className="font-normal text-stone-400">({divisoes.length} classificações)</span>
        </p>
      </div>
      <div className="px-3">
        {divisoes.map((d) => (
          <DivisaoRow key={d.id} divisao={d} />
        ))}
      </div>
    </div>
  );
}

/** Formulário (colapsado por padrão) de nova sub-divisão dentro de um nível. */
function NovaDivisaoForm() {
  const criarDivisao = useCreateDivisao();
  const criarConfig = useCreateDivisaoConfig();
  const [aberto, setAberto] = useState(false);
  const [nivel, setNivel] = useState<LigaNivel>("bairro");
  const [nome, setNome] = useState("");
  const [codigo, setCodigo] = useState("");
  const [ordem, setOrdem] = useState(1);
  const [erro, setErro] = useState<string | null>(null);

  async function handleCriar(e: React.FormEvent) {
    e.preventDefault();
    if (!nome.trim() || !codigo.trim()) return;
    setErro(null);
    try {
      const divisao = await criarDivisao.mutateAsync({ nivel, nome: nome.trim(), codigo: codigo.trim(), ordem });
      await criarConfig.mutateAsync({ divisao: divisao.id, ...CONFIG_PADRAO });
      setNome("");
      setCodigo("");
      setAberto(false);
    } catch (err) {
      setErro(extrairErro(err));
    }
  }

  if (!aberto) {
    return (
      <button
        onClick={() => setAberto(true)}
        className="mb-4 flex items-center gap-1.5 border border-dashed border-stone-300 px-4 py-2 text-xs font-bold tracking-wide text-stone-500 uppercase hover:border-stone-500 hover:text-stone-800"
      >
        <Plus className="h-3.5 w-3.5" /> Nova divisão
      </button>
    );
  }

  return (
    <form onSubmit={handleCriar} className="mb-6 border border-dashed border-stone-300 bg-stone-50 p-4">
      <p className="mb-3 text-sm font-bold text-stone-900">Nova classificação</p>
      <p className="mb-3 text-xs text-stone-500">
        Um degrau novo dentro do nível escolhido — não é uma liga, é a classificação que várias ligas reais (uma por
        região) vão usar. A "Ordem" decide a posição na escada (1 = mais fácil/entrada daquele nível). Promoção sobe
        pra ordem seguinte; no topo do nível, sobe pro próximo nível geográfico (e vice-versa ao rebaixar). Não
        coloque "Liga" no nome — ele é só o rótulo da classificação (ex.: "Bairro Master"), o nome da liga real é
        montado automaticamente com a cidade/região de cada jogador.
      </p>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div>
          <label className={classeLabel}>Nível</label>
          <select className={classeInput} value={nivel} onChange={(e) => setNivel(e.target.value as LigaNivel)}>
            {NIVEIS.map((n) => (
              <option key={n} value={n}>{NIVEL_LABEL[n]}</option>
            ))}
          </select>
        </div>
        <div>
          <label className={classeLabel}>Nome da classificação</label>
          <input className={classeInput} value={nome} onChange={(e) => setNome(e.target.value)} placeholder="Ex.: Bairro Master" />
        </div>
        <div>
          <label className={classeLabel}>Código (slug, único)</label>
          <input className={classeInput} value={codigo} onChange={(e) => setCodigo(e.target.value)} placeholder="bairro-master" />
        </div>
        <div>
          <label className={classeLabel}>Ordem</label>
          <input type="number" className={classeInput} value={ordem} onChange={(e) => setOrdem(Number(e.target.value))} />
        </div>
      </div>
      <div className="mt-3 flex items-center gap-3">
        <button
          type="submit"
          disabled={criarDivisao.isPending || criarConfig.isPending || !nome.trim() || !codigo.trim()}
          className="flex items-center gap-1.5 bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50"
        >
          <Plus className="h-3.5 w-3.5" /> {criarDivisao.isPending || criarConfig.isPending ? "Criando..." : "Criar divisão"}
        </button>
        <button type="button" onClick={() => setAberto(false)} className="text-xs font-semibold text-stone-500 hover:text-stone-900">
          Cancelar
        </button>
      </div>
      <MensagemErro erro={erro} />
    </form>
  );
}

/** Configuração global (`LigaConfigGlobal`, singleton): duração de temporada, recompensas ligadas/desligadas, fórmula de pontuação. */
function ConfigGlobalPanel() {
  const { data: config, isLoading } = useLigaConfigGlobal();
  const atualizar = useUpdateLigaConfigGlobal();
  const [erro, setErro] = useState<string | null>(null);

  const [duracao, setDuracao] = useState(7);
  const [horario, setHorario] = useState("03:00:00");
  const [recompensasAtivas, setRecompensasAtivas] = useState(true);
  const [multiplicadorOdd, setMultiplicadorOdd] = useState(10);
  const [carregado, setCarregado] = useState(false);

  if (config && !carregado) {
    setDuracao(config.duracao_temporada_dias);
    setHorario(config.horario_movimentacao_diaria);
    setRecompensasAtivas(config.recompensas_ativas);
    setMultiplicadorOdd(config.formula_pontos.multiplicador_odd ?? 10);
    setCarregado(true);
  }

  async function handleSalvar(e: React.FormEvent) {
    e.preventDefault();
    setErro(null);
    try {
      await atualizar.mutateAsync({
        duracao_temporada_dias: duracao,
        horario_movimentacao_diaria: horario,
        recompensas_ativas: recompensasAtivas,
        formula_pontos: { multiplicador_odd: multiplicadorOdd },
      });
    } catch (err) {
      setErro(extrairErro(err));
    }
  }

  if (isLoading) return <LoadingState />;

  return (
    <form onSubmit={handleSalvar} className="mb-6 border border-stone-200 bg-white p-4">
      <p className="mb-3 text-sm font-bold text-stone-900">Configuração global</p>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div>
          <label className={classeLabel}>Duração da temporada (dias)</label>
          <input type="number" min={1} className={classeInput} value={duracao} onChange={(e) => setDuracao(Number(e.target.value))} />
        </div>
        <div>
          <label className={classeLabel}>Horário de movimentação (servidor)</label>
          <input type="time" step={1} className={classeInput} value={horario} onChange={(e) => setHorario(e.target.value)} />
        </div>
        <div>
          <label className={classeLabel}>Multiplicador (pontos = isto ÷ probabilidade)</label>
          <input
            type="number" min={0} step={0.5} className={classeInput} value={multiplicadorOdd}
            onChange={(e) => setMultiplicadorOdd(Number(e.target.value))}
          />
        </div>
      </div>
      <label className="mt-3 flex items-center gap-2 text-sm font-semibold text-stone-700">
        <input type="checkbox" className="h-4 w-4 accent-stone-900" checked={recompensasAtivas} onChange={(e) => setRecompensasAtivas(e.target.checked)} />
        Recompensas em Tackle ativas ao fim de cada temporada
      </label>
      <button
        type="submit"
        disabled={atualizar.isPending}
        className="mt-3 bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50"
      >
        {atualizar.isPending ? "Salvando..." : "Salvar configuração global"}
      </button>
      <MensagemErro erro={erro} />
    </form>
  );
}

/**
 * Aba "Divisões" — cada NÍVEL geográfico (Domicílio, Microrregião...) tem
 * VÁRIAS classificações/degraus (ex.: Bairro IV → III → II → I → Elite),
 * cada uma com sua própria config de grupos/vagas de promoção-
 * rebaixamento/critério de desempate/recompensas — não faz sentido aplicar
 * a mesma config pra todas as classificações de um nível, elas são degraus
 * diferentes da mesma escada. A pirâmide de 25 classificações (5 por
 * nível) já vem semeada por `apps/liga/migrations/0005_piramide_completa.py`;
 * esta tela deixa ajustar/adicionar mais. Lista compacta por padrão — cada
 * linha expande só se precisar editar a config dela ou mexer nas
 * recompensas.
 */
export function DivisoesTab() {
  const { data: divisoes, isLoading } = useAdminDivisoes();

  const porNivel = NIVEIS.map((nivel) => ({
    nivel,
    divisoes: (divisoes ?? []).filter((d) => d.nivel === nivel).sort((a, b) => a.ordem - b.ordem),
  })).filter((g) => g.divisoes.length > 0);

  return (
    <div>
      <div className="mb-4 border border-blue-200 bg-blue-50 p-3 text-xs text-blue-900">
        <strong>Cada linha abaixo é uma CLASSIFICAÇÃO, não uma liga.</strong> "Bairro IV" só define as regras (vagas
        de promoção/rebaixamento, tamanho de grupo...) — as ligas de verdade são criadas automaticamente pelo
        sistema, uma por domicílio/cidade/região (ex.: "Liga Araucária IV", "Liga Curitiba IV", "Liga São Paulo IV"
        todas usam a config de "Bairro IV", mas têm participantes e classificação próprios). Você não cria essas
        ligas aqui — elas nascem sozinhas quando jogadores daquela região entram na plataforma.
      </div>
      {legacyGamesEnabled && <ConfigGlobalPanel />}
      <NovaDivisaoForm />

      {isLoading ? (
        <LoadingState />
      ) : porNivel.length === 0 ? (
        <EmptyState title="Nenhuma divisão cadastrada" />
      ) : (
        porNivel.map((g) => <NivelGroup key={g.nivel} nivel={g.nivel} divisoes={g.divisoes} />)
      )}
    </div>
  );
}
