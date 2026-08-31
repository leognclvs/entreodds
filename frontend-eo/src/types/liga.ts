/**
 * Formas do app `apps.liga` (sistema de promoção/rebaixamento territorial —
 * ver docstring de `backend-eo/apps/liga/models.py`) usadas pelo card
 * "Carreira na Liga" da página de perfil. Cobertura parcial de propósito:
 * só os campos usados por essa carta, não o sistema Liga inteiro (telas
 * públicas/admin de Liga ficam para um item futuro do roadmap).
 */

export type LigaNivel = "bairro" | "cidade" | "regional" | "estadual" | "nacional";

export interface LigaDivisao {
  id: string;
  nivel: LigaNivel;
  codigo: string;
  nome: string;
  ordem: number;
}

export interface LigaDivisaoConfig {
  max_participantes_por_grupo: number;
  min_participantes_para_abrir_grupo: number;
  vagas_promocao: number;
  vagas_rebaixamento: number;
  rebaixa_para_origem: boolean;
  rebaixa_origem_apenas_fim_temporada: boolean;
  criterio_desempate: string[];
}

export interface LigaDivisaoComConfig extends LigaDivisao {
  config: LigaDivisaoConfig;
}

export type LigaResultadoMovimentacao = "promovido" | "rebaixado" | "rebaixado_origem" | "mantido";

/** Uma linha da tabela de classificação de UM grupo (`GET /liga/grupo-membros/?grupo=`). */
export interface LigaGrupoMembro {
  id: string;
  grupo: string;
  user: string;
  username: string;
  pontos: string;
  vitorias: number;
  derrotas: number;
  anuladas: number;
  total_previsoes: number;
  posicao: number | null;
  resultado: LigaResultadoMovimentacao | null;
}

/** `GET /api/liga/posicao-atual/{user_id}/` — 404 quando o usuário nunca participou da Liga. */
export interface LigaMembroAtual {
  user: string;
  username: string;
  divisao: string;
  divisao_nome: string;
  grupo: string | null;
  ultimo_pontos: string;
  updated_at: string;
}

export type LigaTipoMovimentacao = "promovido" | "rebaixado" | "rebaixado_origem";

export interface LigaHistoricoMovimentacao {
  id: string;
  user: string;
  temporada: string;
  tipo: LigaTipoMovimentacao;
  divisao_origem: string | null;
  divisao_destino: string | null;
  grupo_origem: string | null;
  grupo_destino: string | null;
  posicao_final_origem: number | null;
  created_at: string;
}

export type LigaTemporadaStatus = "planejada" | "ativa" | "encerrada";

/** Espelha `apps.liga.models.LigaTemporada` — usado pela aba admin "Temporadas". */
export interface LigaTemporada {
  id: string;
  numero: number;
  data_inicio: string;
  data_fim: string;
  duracao_dias: number;
  status: LigaTemporadaStatus;
  created_at: string;
}

export interface FormarGruposResultado {
  usuarios_alocados: number;
}

export interface ProcessarFimTemporadaResultado {
  grupos_processados: number;
  recompensas: number;
}

export type LigaTituloTipo = "campeao" | "vice" | "terceiro";

export interface LigaTitulo {
  id: string;
  user: string;
  username: string;
  temporada: string;
  grupo: string;
  divisao: string;
  tipo: LigaTituloTipo;
  created_at: string;
}
