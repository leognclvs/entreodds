import { useState } from "react";

import { GeoLevelColumn } from "@/components/admin/geo/GeoLevelColumn";
import {
  useAdminBairros,
  useAdminCidades,
  useAdminEstados,
  useAdminPaises,
  useAdminRegionais,
  useCreateBairro,
  useCreateCidade,
  useCreateEstado,
  useCreatePais,
  useCreateRegional,
} from "@/hooks/useGeo";

/**
 * Aba "Geografia" — navegador/criador controlado da hierarquia País → Estado
 * → Regional → Cidade → Bairro, base da origem geográfica permanente da
 * Liga. Antes disso, criar uma região só era possível pelo Django Admin
 * (formulário solto, sem visão do que já existe) — aqui cada nível mostra
 * TUDO que já foi cadastrado (inclusive inativo) antes de deixar staff
 * criar mais um, evitando duplicata (o pedido explícito era "não virar
 * bagunça").
 */
export function GeografiaTab() {
  const [paisId, setPaisId] = useState<string | undefined>();
  const [estadoId, setEstadoId] = useState<string | undefined>();
  const [regionalId, setRegionalId] = useState<string | undefined>();
  const [cidadeId, setCidadeId] = useState<string | undefined>();
  const [bairroId, setBairroId] = useState<string | undefined>();

  const paises = useAdminPaises();
  const estados = useAdminEstados(paisId);
  const regionais = useAdminRegionais(estadoId);
  const cidades = useAdminCidades(regionalId);
  const bairros = useAdminBairros(cidadeId);

  const criarPais = useCreatePais();
  const criarEstado = useCreateEstado(paisId);
  const criarRegional = useCreateRegional(estadoId);
  const criarCidade = useCreateCidade(regionalId);
  const criarBairro = useCreateBairro(cidadeId);

  return (
    <div>
      <p className="mb-4 text-sm text-stone-500">
        Clique num item pra navegar até o próximo nível. Cada coluna mostra tudo que já existe antes de você criar algo novo.
      </p>
      <div className="flex gap-4 overflow-x-auto border border-stone-200 bg-white p-4">
        <GeoLevelColumn
          titulo="País"
          items={paises.data}
          isLoading={paises.isLoading}
          selectedId={paisId}
          onSelect={(id) => {
            setPaisId(id);
            setEstadoId(undefined);
            setRegionalId(undefined);
            setCidadeId(undefined);
            setBairroId(undefined);
          }}
          onCreate={(nome, codigo) => criarPais.mutate({ nome, codigo: codigo || undefined })}
          criando={criarPais.isPending}
        />

        <GeoLevelColumn
          titulo="Estado"
          items={estados.data}
          isLoading={estados.isLoading}
          selectedId={estadoId}
          desabilitado={!paisId}
          placeholderDesabilitado="Escolha um país"
          onSelect={(id) => {
            setEstadoId(id);
            setRegionalId(undefined);
            setCidadeId(undefined);
            setBairroId(undefined);
          }}
          onCreate={(nome, codigo) => paisId && criarEstado.mutate({ nome, codigo: codigo || undefined, pais: paisId })}
          criando={criarEstado.isPending}
        />

        <GeoLevelColumn
          titulo="Regional"
          items={regionais.data}
          isLoading={regionais.isLoading}
          selectedId={regionalId}
          desabilitado={!estadoId}
          placeholderDesabilitado="Escolha um estado"
          onSelect={(id) => {
            setRegionalId(id);
            setCidadeId(undefined);
            setBairroId(undefined);
          }}
          onCreate={(nome, codigo) => estadoId && criarRegional.mutate({ nome, codigo: codigo || undefined, estado: estadoId })}
          criando={criarRegional.isPending}
        />

        <GeoLevelColumn
          titulo="Cidade"
          items={cidades.data}
          isLoading={cidades.isLoading}
          selectedId={cidadeId}
          desabilitado={!regionalId}
          placeholderDesabilitado="Escolha uma regional"
          onSelect={(id) => {
            setCidadeId(id);
            setBairroId(undefined);
          }}
          onCreate={(nome, codigo) => regionalId && criarCidade.mutate({ nome, codigo: codigo || undefined, regional: regionalId })}
          criando={criarCidade.isPending}
        />

        <GeoLevelColumn
          titulo="Bairro"
          items={bairros.data}
          isLoading={bairros.isLoading}
          selectedId={bairroId}
          desabilitado={!cidadeId}
          placeholderDesabilitado="Escolha uma cidade"
          onSelect={setBairroId}
          onCreate={(nome, codigo) => cidadeId && criarBairro.mutate({ nome, codigo: codigo || undefined, cidade: cidadeId })}
          criando={criarBairro.isPending}
        />
      </div>
    </div>
  );
}
