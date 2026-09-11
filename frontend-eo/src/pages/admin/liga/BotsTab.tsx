import { useState } from "react";

import { useApagarBots, useBairros, useCidades, useCriarBots, useEstados, usePaises, useRegionais } from "@/hooks/useGeo";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";

const SELECT_CLASSES = "w-full border border-stone-300 bg-paper px-3 py-2 text-sm text-stone-900 focus:border-stone-600 focus:outline-none disabled:opacity-40";

/**
 * Aba "Bots" — preenche grupos de domicílios com poucos usuários reais (ver
 * `LigaDivisaoConfig.min_participantes_para_abrir_grupo`), com
 * quantidade/pontuação configuráveis. Antes só existia como ação fixa em
 * 10 bots no Django Admin (`GeoBairroAdmin`); aqui vira um formulário de
 * verdade sobre o mesmo endpoint (`POST /geo/bairros/{id}/criar-bots/`).
 */
export function BotsTab() {
  const [paisId, setPaisId] = useState("");
  const [estadoId, setEstadoId] = useState("");
  const [regionalId, setRegionalId] = useState("");
  const [cidadeId, setCidadeId] = useState("");
  const [bairroId, setBairroId] = useState("");

  const [quantidade, setQuantidade] = useState(10);
  const [pontosMin, setPontosMin] = useState(0);
  const [pontosMax, setPontosMax] = useState(10);
  const [mensagem, setMensagem] = useState<string | null>(null);

  const paises = usePaises();
  const estados = useEstados(paisId || undefined);
  const regionais = useRegionais(estadoId || undefined);
  const cidades = useCidades(regionalId || undefined);
  const bairros = useBairros(cidadeId || undefined);

  const criar = useCriarBots(bairroId || undefined);
  const apagar = useApagarBots();

  async function handleCriar(event: React.FormEvent) {
    event.preventDefault();
    if (!bairroId) return;
    setMensagem(null);
    const resultado = await criar.mutateAsync({ quantidade, pontos_min: pontosMin, pontos_max: pontosMax });
    setMensagem(`${resultado.criados} bot(s) criado(s) neste domicílio.`);
  }

  async function handleApagar() {
    if (!bairroId) return;
    if (!window.confirm("Apagar TODOS os bots deste domicílio? A ação não pode ser desfeita.")) return;
    setMensagem(null);
    const resultado = await apagar.mutateAsync(bairroId);
    setMensagem(`${resultado.apagados} bot(s) apagado(s).`);
  }

  return (
    <div className="max-w-2xl">
      <p className="mb-4 text-sm text-stone-500">Escolha o domicílio e quantos bots criar — cada um entra na Liga com origem fixada ali, pontuação aleatória na faixa escolhida.</p>

      <div className="mb-4 grid grid-cols-1 gap-3 sm:grid-cols-2">
        <select className={SELECT_CLASSES} value={paisId} onChange={(e) => { setPaisId(e.target.value); setEstadoId(""); setRegionalId(""); setCidadeId(""); setBairroId(""); }}>
          <option value="">País...</option>
          {(paises.data ?? []).map((p) => (
            <option key={p.id} value={p.id}>{p.nome}</option>
          ))}
        </select>
        <select className={SELECT_CLASSES} value={estadoId} disabled={!paisId} onChange={(e) => { setEstadoId(e.target.value); setRegionalId(""); setCidadeId(""); setBairroId(""); }}>
          <option value="">Estado...</option>
          {(estados.data ?? []).map((e) => (
            <option key={e.id} value={e.id}>{e.nome}</option>
          ))}
        </select>
        <select className={SELECT_CLASSES} value={regionalId} disabled={!estadoId} onChange={(e) => { setRegionalId(e.target.value); setCidadeId(""); setBairroId(""); }}>
          <option value="">Regional...</option>
          {(regionais.data ?? []).map((r) => (
            <option key={r.id} value={r.id}>{r.nome}</option>
          ))}
        </select>
        <select className={SELECT_CLASSES} value={cidadeId} disabled={!regionalId} onChange={(e) => { setCidadeId(e.target.value); setBairroId(""); }}>
          <option value="">Microrregião...</option>
          {(cidades.data ?? []).map((c) => (
            <option key={c.id} value={c.id}>{c.nome}</option>
          ))}
        </select>
        <select className={`${SELECT_CLASSES} sm:col-span-2`} value={bairroId} disabled={!cidadeId} onChange={(e) => setBairroId(e.target.value)}>
          <option value="">Domicílio...</option>
          {(bairros.data ?? []).map((b) => (
            <option key={b.id} value={b.id}>{b.nome}</option>
          ))}
        </select>
      </div>

      <form onSubmit={handleCriar} className="mb-4 grid grid-cols-3 gap-3 border-t border-stone-200 pt-4">
        <div>
          <label className={classeLabel}>Quantidade</label>
          <input type="number" min={1} max={500} className={classeInput} value={quantidade} onChange={(e) => setQuantidade(Number(e.target.value))} />
        </div>
        <div>
          <label className={classeLabel}>Pontos mín.</label>
          <input type="number" min={0} className={classeInput} value={pontosMin} onChange={(e) => setPontosMin(Number(e.target.value))} />
        </div>
        <div>
          <label className={classeLabel}>Pontos máx.</label>
          <input type="number" min={0} className={classeInput} value={pontosMax} onChange={(e) => setPontosMax(Number(e.target.value))} />
        </div>

        <div className="col-span-3 flex items-center gap-3">
          <button
            type="submit"
            disabled={!bairroId || criar.isPending}
            className="bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50"
          >
            {criar.isPending ? "Criando..." : "Criar bots"}
          </button>
          <button
            type="button"
            onClick={handleApagar}
            disabled={!bairroId || apagar.isPending}
            className="border border-red-300 px-4 py-2 text-xs font-bold tracking-wide text-red-600 uppercase hover:bg-red-50 disabled:opacity-50"
          >
            {apagar.isPending ? "Apagando..." : "Apagar bots deste domicílio"}
          </button>
        </div>
      </form>

      {mensagem && <p className="border border-emerald-300 bg-emerald-50 p-2 text-xs text-emerald-700">{mensagem}</p>}
    </div>
  );
}
