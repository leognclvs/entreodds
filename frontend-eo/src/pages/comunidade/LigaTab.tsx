import { Shield, Trophy } from "lucide-react";
import { HonorLeague } from './HonorLeague';

import { GeoOriginPicker } from "@/components/liga/GeoOriginPicker";
import { LigaClassificacao } from "@/components/liga/LigaClassificacao";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useAuth } from "@/hooks/useAuth";
import { useLigaDivisao, useLigaGrupoMembros, useLigaPosicaoAtual } from "@/hooks/useLiga";
import { useMyFullProfile } from "@/hooks/useProfile";

/**
 * Aba "Liga" de Comunidade — a Liga EntreOdds (promoção/rebaixamento
 * territorial, ver `backend-eo/apps/liga/models.py`). Três estados
 * possíveis para o usuário logado:
 *
 * 1. Ainda não definiu a origem geográfica → `GeoOriginPicker`.
 * 2. Já definiu, mas ainda não foi alocado num grupo (o admin aloca via
 *    `LigaTemporadaViewSet.formar_grupos`, ver `AdminColeta`-like ação
 *    staff-only — não há UI pública pra "entrar" além de definir a origem).
 * 3. Já está num grupo → mostra divisão atual + classificação.
 */
export function LigaTab() { return <HonorLeague />; }

export function LegacyLigaTab() {
  const { isAuthenticated } = useAuth();
  const perfil = useMyFullProfile();
  const posicao = useLigaPosicaoAtual(perfil.data?.user);
  const divisao = useLigaDivisao(posicao.data?.divisao);
  const membros = useLigaGrupoMembros(posicao.data?.grupo ?? undefined);

  if (!isAuthenticated) {
    return <EmptyState icon={Shield} title="Faça login para ver sua Liga" description="A Liga acompanha seus palpites públicos por região." />;
  }

  if (perfil.isLoading || posicao.isLoading) return <LoadingState />;

  if (!perfil.data?.geo_bairro) {
    return <GeoOriginPicker username={perfil.data!.username} />;
  }

  if (!posicao.data) {
    return (
      <EmptyState
        icon={Shield}
        title="Origem definida — aguardando o início da temporada"
        description="Assim que a administração abrir os grupos da próxima temporada, você entra automaticamente na sua divisão inicial."
      />
    );
  }

  return (
    <div>
      <div className="mb-4 flex items-center gap-3 border border-stone-200 bg-paper p-4">
        <Shield className="h-8 w-8 flex-shrink-0 text-blue-600" />
        <div>
          <p className="text-[10px] font-semibold tracking-wide text-stone-400 uppercase">Sua liga atual</p>
          <p className="font-serif text-lg font-bold text-stone-900">{posicao.data.nome_liga}</p>
          <p className="text-xs text-stone-400">Classificação: {posicao.data.divisao_nome}</p>
        </div>
      </div>

      {!posicao.data.grupo ? (
        <EmptyState icon={Trophy} title="Sem grupo ativo no momento" description="Você entra num novo grupo quando a próxima temporada abrir." />
      ) : membros.isLoading || divisao.isLoading ? (
        <LoadingState />
      ) : (
        <div className="border border-stone-200 bg-paper p-4">
          <LigaClassificacao linhas={membros.data ?? []} config={divisao.data?.config ?? { vagas_promocao: 0, vagas_rebaixamento: 0, rebaixa_para_origem: false }} meuUserId={perfil.data.user} />
        </div>
      )}
    </div>
  );
}
