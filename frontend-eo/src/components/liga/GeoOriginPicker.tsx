import { AlertCircle, MapPin } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";

import { useBairros, useCidades, useEstados, usePaises, useRegionais } from "@/hooks/useGeo";
import { useDefinirOrigemGeografica } from "@/hooks/useLiga";

const SELECT_CLASSES = "w-full border border-stone-300 bg-paper px-3 py-2.5 text-sm text-stone-900 focus:border-stone-600 focus:outline-none disabled:opacity-40";

/**
 * Seletor em cascata País → Estado → Regional → Microrregião → Domicílio,
 * usado uma única vez para definir a origem geográfica PERMANENTE do
 * usuário (base da posição inicial na Liga — ver
 * `apps.accounts.models.Profile.geo_bairro`).
 * Depois de definida, o backend recusa qualquer tentativa de alterar
 * (`geo_origem_definida_em` já preenchido), então o formulário some da UI —
 * não há "editar origem" aqui de propósito.
 */
export function GeoOriginPicker({ username, onDefined }: { username: string; onDefined?: () => void }) {
  const [paisId, setPaisId] = useState("");
  const [estadoId, setEstadoId] = useState("");
  const [regionalId, setRegionalId] = useState("");
  const [cidadeId, setCidadeId] = useState("");
  const [bairroId, setBairroId] = useState("");

  const paises = usePaises();
  const estados = useEstados(paisId || undefined);
  const regionais = useRegionais(estadoId || undefined);
  const cidades = useCidades(regionalId || undefined);
  const bairros = useBairros(cidadeId || undefined);

  const definir = useDefinirOrigemGeografica(username);

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!bairroId) return;
    definir.mutate(bairroId, { onSuccess: () => onDefined?.() });
  }

  return (
    <div className="border border-stone-200 bg-paper p-5">
      <div className="mb-4 flex items-start gap-2">
        <MapPin className="mt-0.5 h-4 w-4 flex-shrink-0 text-blue-600" />
        <div>
          <h3 className="font-serif text-base font-bold text-stone-900">Defina sua origem para entrar na Liga</h3>
          <p className="mt-0.5 text-xs text-stone-500">
            Essa escolha é <strong>permanente</strong> — não pode ser alterada depois. Ela determina onde você começa
            na pirâmide de divisões (ver{" "}
            <Link to="/regulamento" className="underline underline-offset-2">
              regulamento
            </Link>
            ).
          </p>
        </div>
      </div>

      <form onSubmit={handleSubmit} className="grid grid-cols-1 gap-3 sm:grid-cols-2">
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

        {definir.isError && (
          <div className="flex items-center gap-2 border border-red-200 bg-red-50 px-3 py-2 text-xs font-medium text-red-600 sm:col-span-2">
            <AlertCircle className="h-3.5 w-3.5 flex-shrink-0" /> Não foi possível definir a origem. Tente novamente.
          </div>
        )}

        <button
          type="submit"
          disabled={!bairroId || definir.isPending}
          className="bg-stone-900 px-5 py-2.5 text-sm font-semibold text-paper hover:bg-stone-700 disabled:opacity-50 sm:col-span-2"
        >
          {definir.isPending ? "Confirmando..." : "Confirmar origem e entrar na Liga"}
        </button>
      </form>
    </div>
  );
}
