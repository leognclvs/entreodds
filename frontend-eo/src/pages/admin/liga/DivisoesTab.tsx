import { clsx } from "clsx";
import { Plus, Trash2 } from "lucide-react";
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
import type { LigaDivisaoComConfig, LigaNivel } from "@/types/liga";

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

/** Configuração global (`LigaConfigGlobal`, singleton): duração de temporada, recompensas ligadas/desligadas, fórmula de pontuação. */
function ConfigGlobalPanel() {
  const { data: config, isLoading } = useLigaConfigGlobal();
  const atualizar = useUpdateLigaConfigGlobal();

  const [duracao, setDuracao] = useState(7);
  const [horario, setHorario] = useState("03:00:00");
  const [recompensasAtivas, setRecompensasAtivas] = useState(true);
  const [porAcerto, setPorAcerto] = useState(1);
  const [pesoOdd, setPesoOdd] = useState(0);
  const [carregado, setCarregado] = useState(false);

  if (config && !carregado) {
    setDuracao(config.duracao_temporada_dias);
    setHorario(config.horario_movimentacao_diaria);
    setRecompensasAtivas(config.recompensas_ativas);
    setPorAcerto(config.formula_pontos.por_acerto ?? 1);
    setPesoOdd(config.formula_pontos.peso_odd ?? 0);
    setCarregado(true);
  }

  function handleSalvar(e: React.FormEvent) {
    e.preventDefault();
    atualizar.mutate({
      duracao_temporada_dias: duracao,
      horario_movimentacao_diaria: horario,
      recompensas_ativas: recompensasAtivas,
      formula_pontos: { por_acerto: porAcerto, peso_odd: pesoOdd },
    });
  }

  if (isLoading) return <LoadingState />;

  return (
    <form onSubmit={handleSalvar} className="mb-8 border border-stone-200 bg-white p-4">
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
          <label className={classeLabel}>Pontos por acerto</label>
          <input type="number" min={0} className={classeInput} value={porAcerto} onChange={(e) => setPorAcerto(Number(e.target.value))} />
        </div>
        <div>
          <label className={classeLabel}>Peso da odd na pontuação</label>
          <input type="number" min={0} step={0.1} className={classeInput} value={pesoOdd} onChange={(e) => setPesoOdd(Number(e.target.value))} />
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
    </form>
  );
}

/** Recompensas (Tackle por faixa de posição) de UMA divisão — abre sob demanda pra não pesar a listagem principal. */
function RecompensasDaDivisao({ divisaoId }: { divisaoId: string }) {
  const { data: recompensas, isLoading } = useAdminRecompensas(divisaoId);
  const criar = useCreateRecompensa();
  const apagar = useDeleteRecompensa();

  const [posMin, setPosMin] = useState(1);
  const [posMax, setPosMax] = useState(1);
  const [tackle, setTackle] = useState(0);

  function handleAdicionar(e: React.FormEvent) {
    e.preventDefault();
    criar.mutate({
      divisao: divisaoId, posicao_min: posMin, posicao_max: posMax,
      tackle_amount: tackle, gera_classificacao_continental: false, ativo: true,
    });
  }

  return (
    <div className="border-t border-stone-100 pt-3">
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
    </div>
  );
}

/** UMA divisão: nome/ordem editáveis, config de grupos/vagas/promoção/rebaixamento, e as recompensas dela. */
function DivisaoCard({ divisao }: { divisao: LigaDivisaoComConfig }) {
  const atualizarDivisao = useUpdateDivisao();
  const apagarDivisao = useDeleteDivisao();
  const criarConfig = useCreateDivisaoConfig();
  const atualizarConfig = useUpdateDivisaoConfig();
  const [mostrarRecompensas, setMostrarRecompensas] = useState(false);

  const cfg = divisao.config;
  const [nome, setNome] = useState(divisao.nome);
  const [ordem, setOrdem] = useState(divisao.ordem);

  const [maxGrupo, setMaxGrupo] = useState(cfg?.max_participantes_por_grupo ?? 20);
  const [minAbrir, setMinAbrir] = useState(cfg?.min_participantes_para_abrir_grupo ?? 6);
  const [vagasPromocao, setVagasPromocao] = useState(cfg?.vagas_promocao ?? 2);
  const [vagasRebaixamento, setVagasRebaixamento] = useState(cfg?.vagas_rebaixamento ?? 2);
  const [rebaixaOrigem, setRebaixaOrigem] = useState(cfg?.rebaixa_para_origem ?? false);
  const [criterios, setCriterios] = useState<string[]>(cfg?.criterio_desempate ?? ["pontos", "vitorias", "total_previsoes"]);

  function toggleCriterio(key: string) {
    setCriterios((c) => (c.includes(key) ? c.filter((x) => x !== key) : [...c, key]));
  }

  function handleSalvarNome(e: React.FormEvent) {
    e.preventDefault();
    atualizarDivisao.mutate({ id: divisao.id, input: { nome, ordem } });
  }

  function handleSalvarConfig() {
    const input = {
      max_participantes_por_grupo: maxGrupo,
      min_participantes_para_abrir_grupo: minAbrir,
      vagas_promocao: vagasPromocao,
      vagas_rebaixamento: vagasRebaixamento,
      rebaixa_para_origem: rebaixaOrigem,
      criterio_desempate: criterios,
    };
    if (cfg) {
      atualizarConfig.mutate({ id: cfg.id, input });
    } else {
      criarConfig.mutate({
        divisao: divisao.id,
        rebaixa_origem_apenas_fim_temporada: true,
        ...input,
      });
    }
  }

  function handleApagar() {
    if (!window.confirm(`Apagar a divisão "${divisao.nome}"? Só é seguro se ela nunca teve grupo/usuário.`)) return;
    apagarDivisao.mutate(divisao.id);
  }

  const salvandoConfig = criarConfig.isPending || atualizarConfig.isPending;

  return (
    <div className="border border-stone-200 bg-white p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <form onSubmit={handleSalvarNome} className="flex flex-wrap items-end gap-2">
          <span className="border border-stone-200 bg-stone-50 px-2 py-1 text-[10px] font-bold tracking-wider text-stone-500 uppercase">
            {NIVEL_LABEL[divisao.nivel]}
          </span>
          <input className={`${classeInput} w-40 text-sm`} value={nome} onChange={(e) => setNome(e.target.value)} />
          <input
            type="number"
            className={`${classeInput} w-16 text-sm`}
            value={ordem}
            onChange={(e) => setOrdem(Number(e.target.value))}
            title="Ordem de exibição dentro do nível"
          />
          <button
            type="submit"
            disabled={atualizarDivisao.isPending}
            className="border border-stone-300 px-3 py-1.5 text-[11px] font-bold text-stone-700 uppercase hover:bg-stone-100 disabled:opacity-50"
          >
            Salvar nome
          </button>
        </form>
        <button onClick={handleApagar} className="text-stone-400 hover:text-red-600" title="Apagar divisão">
          <Trash2 className="h-4 w-4" />
        </button>
      </div>

      {!cfg && (
        <p className="mb-2 border border-amber-200 bg-amber-50 px-2 py-1 text-xs text-amber-700">
          Divisão sem configuração ainda — preencha e salve abaixo pra ela funcionar de verdade.
        </p>
      )}

      <div className="grid grid-cols-2 gap-3 border-t border-stone-100 pt-3 sm:grid-cols-4">
        <div>
          <label className={classeLabel}>Máx. por grupo</label>
          <input type="number" min={2} className={classeInput} value={maxGrupo} onChange={(e) => setMaxGrupo(Number(e.target.value))} />
        </div>
        <div>
          <label className={classeLabel}>Mín. p/ abrir sem bots</label>
          <input type="number" min={1} className={classeInput} value={minAbrir} onChange={(e) => setMinAbrir(Number(e.target.value))} />
        </div>
        <div>
          <label className={classeLabel}>Vagas de promoção</label>
          <input type="number" min={0} className={classeInput} value={vagasPromocao} onChange={(e) => setVagasPromocao(Number(e.target.value))} />
        </div>
        <div>
          <label className={classeLabel}>Vagas de rebaixamento</label>
          <input type="number" min={0} className={classeInput} value={vagasRebaixamento} onChange={(e) => setVagasRebaixamento(Number(e.target.value))} />
        </div>
      </div>

      <label className="mt-3 flex items-center gap-2 text-sm text-stone-700">
        <input type="checkbox" className="h-4 w-4 accent-stone-900" checked={rebaixaOrigem} onChange={(e) => setRebaixaOrigem(e.target.checked)} />
        Ao rebaixar, manda direto pro domicílio de origem (pula níveis intermediários)
      </label>

      <div className="mt-3">
        <label className={classeLabel}>Critério de desempate (ordem de prioridade ao marcar)</label>
        <div className="flex flex-wrap gap-2">
          {CRITERIOS_DISPONIVEIS.map((c) => {
            const posicao = criterios.indexOf(c.key);
            return (
              <button
                type="button"
                key={c.key}
                onClick={() => toggleCriterio(c.key)}
                className={clsx(
                  "border px-2.5 py-1 text-xs font-semibold",
                  posicao >= 0 ? "border-stone-800 bg-stone-800 text-paper" : "border-stone-200 text-stone-500 hover:border-stone-400",
                )}
              >
                {posicao >= 0 ? `${posicao + 1}. ` : ""}
                {c.label}
              </button>
            );
          })}
        </div>
      </div>

      <button
        onClick={handleSalvarConfig}
        disabled={salvandoConfig}
        className="mt-3 bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50"
      >
        {salvandoConfig ? "Salvando..." : cfg ? "Salvar configuração" : "Criar configuração"}
      </button>

      <div className="mt-4">
        <button onClick={() => setMostrarRecompensas((v) => !v)} className="text-xs font-semibold text-stone-500 underline underline-offset-2 hover:text-stone-800">
          {mostrarRecompensas ? "Ocultar recompensas" : "Ver/editar recompensas"}
        </button>
        {mostrarRecompensas && (
          <div className="mt-2">
            <RecompensasDaDivisao divisaoId={divisao.id} />
          </div>
        )}
      </div>
    </div>
  );
}

/** Formulário de nova divisão (sub-divisão dentro de um nível, ex.: "Domicílio Elite"). */
function NovaDivisaoForm() {
  const criarDivisao = useCreateDivisao();
  const criarConfig = useCreateDivisaoConfig();
  const [nivel, setNivel] = useState<LigaNivel>("bairro");
  const [nome, setNome] = useState("");
  const [codigo, setCodigo] = useState("");
  const [ordem, setOrdem] = useState(1);

  async function handleCriar(e: React.FormEvent) {
    e.preventDefault();
    if (!nome.trim() || !codigo.trim()) return;
    const divisao = await criarDivisao.mutateAsync({ nivel, nome: nome.trim(), codigo: codigo.trim(), ordem });
    await criarConfig.mutateAsync({
      divisao: divisao.id,
      max_participantes_por_grupo: 20,
      min_participantes_para_abrir_grupo: 6,
      vagas_promocao: 2,
      vagas_rebaixamento: 2,
      rebaixa_para_origem: false,
      rebaixa_origem_apenas_fim_temporada: true,
      criterio_desempate: ["pontos", "vitorias", "total_previsoes"],
    });
    setNome("");
    setCodigo("");
  }

  return (
    <form onSubmit={handleCriar} className="mb-6 border border-dashed border-stone-300 bg-stone-50 p-4">
      <p className="mb-3 text-sm font-bold text-stone-900">Nova divisão</p>
      <p className="mb-3 text-xs text-stone-500">
        Uma sub-divisão dentro do mesmo nível (ex.: "Domicílio Elite" separada da "Domicílio" comum). A promoção
        automática só reconhece a de MENOR ordem de cada nível — extras servem pra exibição/organização manual.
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
          <label className={classeLabel}>Nome</label>
          <input className={classeInput} value={nome} onChange={(e) => setNome(e.target.value)} placeholder="Ex.: Domicílio Elite" />
        </div>
        <div>
          <label className={classeLabel}>Código (slug, único)</label>
          <input className={classeInput} value={codigo} onChange={(e) => setCodigo(e.target.value)} placeholder="domicilio-elite" />
        </div>
        <div>
          <label className={classeLabel}>Ordem</label>
          <input type="number" className={classeInput} value={ordem} onChange={(e) => setOrdem(Number(e.target.value))} />
        </div>
      </div>
      <button
        type="submit"
        disabled={criarDivisao.isPending || criarConfig.isPending || !nome.trim() || !codigo.trim()}
        className="mt-3 flex items-center gap-1.5 bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50"
      >
        <Plus className="h-3.5 w-3.5" /> {criarDivisao.isPending || criarConfig.isPending ? "Criando..." : "Criar divisão"}
      </button>
    </form>
  );
}

/**
 * Aba "Divisões" — o que faltava pra criação/config de ligas de verdade:
 * tamanho de grupo, vagas de promoção/rebaixamento, critério de desempate e
 * recompensas por divisão, mais a configuração global (duração de
 * temporada, fórmula de pontos). O backend já tinha CRUD staff-write
 * completo pra tudo isso (`LigaDivisaoViewSet`/`LigaConfigGlobalView`/
 * `LigaRecompensaViewSet`) — só faltava expor a config de divisão pra
 * escrita (`LigaDivisaoConfigViewSet`, novo) e o frontend consumir.
 */
export function DivisoesTab() {
  const { data: divisoes, isLoading } = useAdminDivisoes();

  const ordenadas = [...(divisoes ?? [])].sort((a, b) => {
    const in1 = NIVEIS.indexOf(a.nivel);
    const in2 = NIVEIS.indexOf(b.nivel);
    return in1 !== in2 ? in1 - in2 : a.ordem - b.ordem;
  });

  return (
    <div>
      <ConfigGlobalPanel />

      <NovaDivisaoForm />

      {isLoading ? (
        <LoadingState />
      ) : ordenadas.length === 0 ? (
        <EmptyState title="Nenhuma divisão cadastrada" />
      ) : (
        <div className="space-y-4">
          {ordenadas.map((d) => (
            <DivisaoCard key={d.id} divisao={d} />
          ))}
        </div>
      )}
    </div>
  );
}
