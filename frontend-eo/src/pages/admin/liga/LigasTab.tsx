import { Plus, Trash2 } from "lucide-react";
import { useMemo, useState } from "react";

import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useBairros, useCidades, useEstados, usePaises, useRegionais } from "@/hooks/useGeo";
import {
  useAdminDivisoes,
  useAdminGrupos,
  useCreateGrupo,
  useDeleteGrupo,
  useLigaTemporadas,
} from "@/hooks/useLiga";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";
import type { LigaNivel } from "@/types/liga";

const NIVEL_LABEL: Record<LigaNivel, string> = {
  bairro: "Domicílio",
  cidade: "Microrregião",
  regional: "Regional",
  estadual: "Estadual",
  nacional: "Nacional",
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

/**
 * Formulário de criação de uma liga real — escolhe a classificação
 * (`LigaDivisao`), depois o escopo geográfico ATÉ o nível dela (nacional
 * não pede geografia; bairro pede a cascata inteira país→...→domicílio).
 * O nome final ("Liga Araucária IV") é composto pelo backend a partir
 * disso — não é digitado aqui.
 */
function NovaLigaForm({ temporadaId }: { temporadaId: string }) {
  const { data: divisoes } = useAdminDivisoes();
  const criar = useCreateGrupo();
  const [erro, setErro] = useState<string | null>(null);

  const [divisaoId, setDivisaoId] = useState("");
  const [paisId, setPaisId] = useState("");
  const [estadoId, setEstadoId] = useState("");
  const [regionalId, setRegionalId] = useState("");
  const [cidadeId, setCidadeId] = useState("");
  const [bairroId, setBairroId] = useState("");
  const [grupoNumero, setGrupoNumero] = useState(1);

  const divisao = (divisoes ?? []).find((d) => d.id === divisaoId);
  const nivel = divisao?.nivel;

  const paises = usePaises();
  const estados = useEstados(paisId || undefined);
  const regionais = useRegionais(estadoId || undefined);
  const cidades = useCidades(regionalId || undefined);
  const bairros = useBairros(cidadeId || undefined);

  const divisoesPorNivel = useMemo(() => {
    const grupos: Record<string, typeof divisoes> = {};
    for (const d of divisoes ?? []) {
      (grupos[d.nivel] ??= []).push(d);
    }
    return grupos;
  }, [divisoes]);

  const geoOk =
    nivel === "nacional" ||
    (nivel === "estadual" && estadoId) ||
    (nivel === "regional" && regionalId) ||
    (nivel === "cidade" && cidadeId) ||
    (nivel === "bairro" && bairroId);

  async function handleCriar(e: React.FormEvent) {
    e.preventDefault();
    if (!divisaoId || !geoOk) return;
    setErro(null);
    try {
      await criar.mutateAsync({
        temporada: temporadaId,
        divisao: divisaoId,
        grupo_numero: grupoNumero,
        geo_pais: paisId || null,
        geo_estado: estadoId || null,
        geo_regional: regionalId || null,
        geo_cidade: cidadeId || null,
        geo_bairro: bairroId || null,
      });
      setDivisaoId("");
      setPaisId("");
      setEstadoId("");
      setRegionalId("");
      setCidadeId("");
      setBairroId("");
      setGrupoNumero(1);
    } catch (err) {
      setErro(extrairErro(err));
    }
  }

  return (
    <form onSubmit={handleCriar} className="mb-6 border border-dashed border-stone-300 bg-stone-50 p-4">
      <p className="mb-3 text-sm font-bold text-stone-900">Nova liga</p>
      <p className="mb-3 text-xs text-stone-500">
        Escolha a classificação e o escopo geográfico dela — o nome da liga (ex.: "Liga Araucária IV") é montado
        automaticamente a partir disso.
      </p>

      <div className="mb-3">
        <label className={classeLabel}>Classificação</label>
        <select className={classeInput} value={divisaoId} onChange={(e) => { setDivisaoId(e.target.value); setPaisId(""); setEstadoId(""); setRegionalId(""); setCidadeId(""); setBairroId(""); }}>
          <option value="">Selecione...</option>
          {Object.entries(divisoesPorNivel).map(([niv, lista]) => (
            <optgroup key={niv} label={NIVEL_LABEL[niv as LigaNivel]}>
              {(lista ?? []).sort((a, b) => a.ordem - b.ordem).map((d) => (
                <option key={d.id} value={d.id}>{d.nome}</option>
              ))}
            </optgroup>
          ))}
        </select>
      </div>

      {nivel && nivel !== "nacional" && (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label className={classeLabel}>País</label>
            <select className={classeInput} value={paisId} onChange={(e) => { setPaisId(e.target.value); setEstadoId(""); setRegionalId(""); setCidadeId(""); setBairroId(""); }}>
              <option value="">Selecione...</option>
              {(paises.data ?? []).map((p) => <option key={p.id} value={p.id}>{p.nome}</option>)}
            </select>
          </div>
          <div>
            <label className={classeLabel}>Estado</label>
            <select className={classeInput} value={estadoId} disabled={!paisId} onChange={(e) => { setEstadoId(e.target.value); setRegionalId(""); setCidadeId(""); setBairroId(""); }}>
              <option value="">Selecione...</option>
              {(estados.data ?? []).map((es) => <option key={es.id} value={es.id}>{es.nome}</option>)}
            </select>
          </div>
          {(nivel === "regional" || nivel === "cidade" || nivel === "bairro") && (
            <div>
              <label className={classeLabel}>Regional</label>
              <select className={classeInput} value={regionalId} disabled={!estadoId} onChange={(e) => { setRegionalId(e.target.value); setCidadeId(""); setBairroId(""); }}>
                <option value="">Selecione...</option>
                {(regionais.data ?? []).map((r) => <option key={r.id} value={r.id}>{r.nome}</option>)}
              </select>
            </div>
          )}
          {(nivel === "cidade" || nivel === "bairro") && (
            <div>
              <label className={classeLabel}>Microrregião</label>
              <select className={classeInput} value={cidadeId} disabled={!regionalId} onChange={(e) => { setCidadeId(e.target.value); setBairroId(""); }}>
                <option value="">Selecione...</option>
                {(cidades.data ?? []).map((c) => <option key={c.id} value={c.id}>{c.nome}</option>)}
              </select>
            </div>
          )}
          {nivel === "bairro" && (
            <div>
              <label className={classeLabel}>Domicílio</label>
              <select className={classeInput} value={bairroId} disabled={!cidadeId} onChange={(e) => setBairroId(e.target.value)}>
                <option value="">Selecione...</option>
                {(bairros.data ?? []).map((b) => <option key={b.id} value={b.id}>{b.nome}</option>)}
              </select>
            </div>
          )}
        </div>
      )}

      <div className="mt-3">
        <label className={classeLabel}>Número do grupo (se já houver um cheio nesse escopo, crie o próximo)</label>
        <input type="number" min={1} className={`${classeInput} w-24`} value={grupoNumero} onChange={(e) => setGrupoNumero(Number(e.target.value))} />
      </div>

      <button
        type="submit"
        disabled={criar.isPending || !divisaoId || !geoOk}
        className="mt-3 flex items-center gap-1.5 bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50"
      >
        <Plus className="h-3.5 w-3.5" /> {criar.isPending ? "Criando..." : "Criar liga"}
      </button>
      <MensagemErro erro={erro} />
    </form>
  );
}

/** Lista compacta das ligas já criadas na temporada selecionada. */
function ListaLigas({ temporadaId }: { temporadaId: string }) {
  const { data: grupos, isLoading } = useAdminGrupos(temporadaId);
  const apagar = useDeleteGrupo();
  const [erro, setErro] = useState<string | null>(null);

  function handleApagar(id: string) {
    if (!window.confirm("Apagar esta liga? Só é seguro se ela nunca teve membro.")) return;
    setErro(null);
    apagar.mutate({ id, temporada: temporadaId }, { onError: (err) => setErro(extrairErro(err)) });
  }

  if (isLoading) return <LoadingState />;
  if (!grupos || grupos.length === 0) return <EmptyState title="Nenhuma liga criada nesta temporada ainda" />;

  return (
    <div className="border border-stone-200 bg-white">
      {grupos.map((g) => (
        <div key={g.id} className="flex items-center justify-between gap-2 border-t border-stone-100 px-3 py-2 first:border-t-0">
          <div>
            <p className="text-sm font-bold text-stone-900">{g.nome_liga}</p>
            <p className="text-[11px] text-stone-400">
              {g.divisao_nome} · grupo #{g.grupo_numero} · {g.status === "ativo" ? "ativo" : "encerrado"}
            </p>
          </div>
          <button onClick={() => handleApagar(g.id)} className="shrink-0 text-stone-400 hover:text-red-600" title="Apagar liga">
            <Trash2 className="h-3.5 w-3.5" />
          </button>
        </div>
      ))}
      <MensagemErro erro={erro} />
    </div>
  );
}

/**
 * Aba "Ligas" — aqui o admin cria as ligas REAIS e concretas (`LigaGrupo`):
 * uma classificação (`LigaDivisao`) + um escopo geográfico específico, ex.:
 * "Bairro IV" em Araucária vira "Liga Araucária IV". Antes disso, o sistema
 * criava esses grupos sozinho conforme os usuários eram alocados
 * (`services.formar_grupos` → `obter_ou_criar_grupo`); esse comportamento
 * automático continua existindo só como rede de segurança (se um usuário
 * cair numa região sem liga criada ainda, ele não fica sem alocação), mas
 * o caminho principal agora é curado aqui.
 */
export function LigasTab() {
  const { data: temporadas } = useLigaTemporadas();
  const [temporadaId, setTemporadaId] = useState("");

  const temporadaAtual = (temporadas ?? []).find((t) => t.id === temporadaId) ?? (temporadas ?? [])[0];

  return (
    <div>
      <div className="mb-4 border border-blue-200 bg-blue-50 p-3 text-xs text-blue-900">
        <strong>Aqui você cria as ligas de verdade.</strong> Escolha uma classificação (ex.: "Bairro IV") e a
        região dela (ex.: Araucária) — o sistema monta o nome ("Liga Araucária IV") e passa a usar essa liga para
        alocar os jogadores daquela região, em vez de criar uma sozinho.
      </div>

      <div className="mb-4">
        <label className={classeLabel}>Temporada</label>
        <select className={classeInput} value={temporadaAtual?.id ?? ""} onChange={(e) => setTemporadaId(e.target.value)}>
          {(temporadas ?? []).map((t) => (
            <option key={t.id} value={t.id}>Temporada #{t.numero}</option>
          ))}
        </select>
      </div>

      {!temporadaAtual ? (
        <EmptyState title="Nenhuma temporada cadastrada ainda" description="Crie uma temporada na aba Temporadas primeiro." />
      ) : (
        <>
          <NovaLigaForm temporadaId={temporadaAtual.id} />
          <ListaLigas temporadaId={temporadaAtual.id} />
        </>
      )}
    </div>
  );
}
