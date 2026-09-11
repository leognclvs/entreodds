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
  id: string;
  divisao: string;
  max_participantes_por_grupo: number;
  min_participantes_para_abrir_grupo: number;
  vagas_promocao: number;
  vagas_rebaixamento: number;
  rebaixa_para_origem: boolean;
  rebaixa_origem_apenas_fim_temporada: boolean;
  criterio_desempate: string[];
}

export interface LigaDivisaoComConfig extends LigaDivisao {
  config: LigaDivisaoConfig | null;
}

/** Uma liga real e concreta — classificação + escopo geográfico (ver `apps.liga.models.LigaGrupo`). Criada manualmente pelo admin (`POST /liga/grupos/`). */
export interface LigaGrupo {
  id: string;
  temporada: string;
  divisao: string;
  divisao_nome: string;
  /** Nome de exibição já pronto, ex.: "Liga Araucária IV" — ver `apps.liga.models.nome_liga_completo`. */
  nome_liga: string;
  geo_pais: string | null;
  geo_estado: string | null;
  geo_regional: string | null;
  geo_cidade: string | null;
  geo_bairro: string | null;
  grupo_numero: number;
  status: "ativo" | "encerrado";
  created_at: string;
}

/** Espelha `apps.liga.models.LigaConfigGlobal` (singleton) — `GET/PATCH /liga/config/`. */
export interface LigaConfigGlobalData {
  id: number;
  duracao_temporada_dias: number;
  horario_movimentacao_diaria: string;
  recompensas_ativas: boolean;
  /** `pontos_do_palpite = multiplicador_odd × odd` quando o palpite ganha (padrão: 10). */
  formula_pontos: { multiplicador_odd?: number };
  updated_at: string;
}

/** Espelha `apps.liga.models.LigaRecompensa` — premiação em Tackle por faixa de posição numa divisão. */
export interface LigaRecompensa {
  id: string;
  divisao: string;
  posicao_min: number;
  posicao_max: number;
  tackle_amount: number;
  gera_classificacao_continental: boolean;
  ativo: boolean;
  created_at: string;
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
  /** Nome da liga real e concreta (classificação + geografia), ex.: "Liga Araucária IV" — `divisao_nome` sozinho ("Bairro IV") é só a classificação, compartilhada por várias ligas. */
  nome_liga: string;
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
