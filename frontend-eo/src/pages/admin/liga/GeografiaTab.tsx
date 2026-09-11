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
  useDeleteBairro,
  useDeleteCidade,
  useDeleteEstado,
  useDeletePais,
  useDeleteRegional,
  useUpdateBairro,
  useUpdateCidade,
  useUpdateEstado,
  useUpdatePais,
  useUpdateRegional,
} from "@/hooks/useGeo";

/**
 * Aba "Geografia" — navegador/criador/editor controlado da hierarquia País
 * → Estado → Regional → Microrregião → Domicílio, base da origem geográfica
 * permanente da Liga. Cada nível mostra TUDO que já foi cadastrado
 * (inclusive inativo) antes de deixar staff criar mais um, evitando
 * duplicata — e agora também deixa renomear/reordenar/ativar-desativar/
 * apagar (o CRUD já existia no backend, só faltava o frontend consumir
 * PATCH/DELETE, não só POST).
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

  const atualizarPais = useUpdatePais();
  const atualizarEstado = useUpdateEstado(paisId);
  const atualizarRegional = useUpdateRegional(estadoId);
  const atualizarCidade = useUpdateCidade(regionalId);
  const atualizarBairro = useUpdateBairro(cidadeId);

  const apagarPais = useDeletePais();
  const apagarEstado = useDeleteEstado(paisId);
  const apagarRegional = useDeleteRegional(estadoId);
  const apagarCidade = useDeleteCidade(regionalId);
  const apagarBairro = useDeleteBairro(cidadeId);

  return (
    <div>
      <p className="mb-4 text-sm text-stone-500">
        Clique num item pra navegar até o próximo nível, ou no lápis pra editar (nome, código, ordem, ativo/inativo) ou apagar.
        Cada coluna mostra tudo que já existe antes de você criar algo novo.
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
          onUpdate={(id, input) => atualizarPais.mutate({ id, input })}
          onDelete={(id) => {
            apagarPais.mutate(id);
            if (id === paisId) setPaisId(undefined);
          }}
          salvando={atualizarPais.isPending}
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
          onUpdate={(id, input) => atualizarEstado.mutate({ id, input })}
          onDelete={(id) => {
            apagarEstado.mutate(id);
            if (id === estadoId) setEstadoId(undefined);
          }}
          salvando={atualizarEstado.isPending}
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
          onUpdate={(id, input) => atualizarRegional.mutate({ id, input })}
          onDelete={(id) => {
            apagarRegional.mutate(id);
            if (id === regionalId) setRegionalId(undefined);
          }}
          salvando={atualizarRegional.isPending}
        />

        <GeoLevelColumn
          titulo="Microrregião"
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
          onUpdate={(id, input) => atualizarCidade.mutate({ id, input })}
          onDelete={(id) => {
            apagarCidade.mutate(id);
            if (id === cidadeId) setCidadeId(undefined);
          }}
          salvando={atualizarCidade.isPending}
        />

        <GeoLevelColumn
          titulo="Domicílio"
          items={bairros.data}
          isLoading={bairros.isLoading}
          selectedId={bairroId}
          desabilitado={!cidadeId}
          placeholderDesabilitado="Escolha uma microrregião"
          onSelect={setBairroId}
          onCreate={(nome, codigo) => cidadeId && criarBairro.mutate({ nome, codigo: codigo || undefined, cidade: cidadeId })}
          criando={criarBairro.isPending}
          onUpdate={(id, input) => atualizarBairro.mutate({ id, input })}
          onDelete={(id) => {
            apagarBairro.mutate(id);
            if (id === bairroId) setBairroId(undefined);
          }}
          salvando={atualizarBairro.isPending}
        />
      </div>
    </div>
  );
}
