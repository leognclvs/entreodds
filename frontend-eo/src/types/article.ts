/**
 * Espelha `ArticleListSerializer`/`ArticleDetailSerializer` de
 * `apps/content/serializers.py` no backend. Mantido em sincronia manual —
 * se um campo for adicionado/removido lá, precisa ser refletido aqui.
 * Nomes em snake_case de propósito (não convertidos para camelCase): é
 * exatamente o formato que a API devolve, então não existe camada de
 * tradução escondida entre o JSON e o componente que o consome.
 */

export type ArticleCategory = "noticia" | "analise" | "estatisticas" | "odds";
export type ArticleStatus = "rascunho" | "publicado" | "arquivado";

/** Forma "enxuta" — o que a listagem (`GET /content/articles/`) devolve. */
export interface ArticleListItem {
  id: string;
  slug: string;
  title: string;
  subtitle: string;
  summary: string;
  author: string;
  author_username: string | null;
  category: ArticleCategory;
  competition: string;
  /** Slug estável da competição (calculado no backend — `apps.content.utils.slug_competicao`), usado para montar a URL amigável `football/{categoria}/{competicao}/{n}`. */
  competition_slug: string;
  /** Posição sequencial dentro de (categoria, competição) — só existe (não-null) para Notícia/Análise; Estatísticas/Odds continuam só com `/artigo/{slug}`. */
  sequence_number: number | null;
  tags: string[];
  published_at: string;
  read_time: number;
  featured: boolean;
  is_premium?: boolean;
  has_access?: boolean;
  status: ArticleStatus;
  image: string | null;
}

/** Forma completa — o que o detalhe (`GET /content/articles/{slug}/`) devolve. */
export interface Article extends ArticleListItem {
  content: string;
  /** Times citados no artigo — só vem no detalhe (`ArticleDetailSerializer`), a listagem (`ArticleListSerializer`) não inclui este campo. */
  teams: string[];
  /** Vínculo estruturado com `content.Author` — `author` (texto) continua sendo o nome de exibição "congelado"; ver docstring do model no backend. */
  author_fk: string | null;
  author_bio: string | null;
  confidence_level: number | null;
  metrics: Record<string, unknown>;
  game_projection: Record<string, unknown> | null;
  tactical_notes: string[] | null;
  recent_form: Record<string, unknown> | null;
  market_analysis: Record<string, unknown> | null;
  created_at: string;
}

/** Espelha `content.Author` — ver `apps/content/serializers.py:AuthorSerializer`. */
export interface Author {
  id: string;
  name: string;
  role: string;
  bio: string;
  avatar: string | null;
  twitter: string | null;
  linkedin: string | null;
  instagram: string | null;
  github: string | null;
  website: string | null;
  email: string | null;
  status: "ativo" | "inativo";
  created_at: string;
}

/** Campos editáveis do formulário admin de autor — mesmo padrão de `TeamFormInput` (`types/catalogAdmin.ts`): `image` é `File | null`, enviada à parte. */
export interface AuthorFormInput {
  name: string;
  role: string;
  bio: string;
  twitter: string;
  linkedin: string;
  instagram: string;
  github: string;
  website: string;
  email: string;
  status: "ativo" | "inativo";
  image?: File | null;
}

/**
 * Campos editáveis pelo formulário do painel administrativo (ver
 * `hooks/useAdminArticles.ts`). Os 4 campos "avançados"
 * (`metrics_json`/`game_projection_json`/`recent_form_json`/
 * `market_analysis_json`) guardam JSON como TEXTO no formulário — a
 * estrutura de cada um é livre (dict aberto, ver docstring do model) e não
 * ganhou uma UI dedicada por campo ainda (o site antigo tinha editores
 * estruturados pra cada um; aqui, edição de JSON cru cobre o mesmo caso de
 * uso com uma fração do código, ao custo de exigir que quem preenche saiba
 * a "forma" esperada de cada bloco).
 */
export interface ArticleFormInput {
  is_premium?: boolean;
  slug: string;
  title: string;
  subtitle: string;
  summary: string;
  content: string;
  author: string;
  author_fk: string | null;
  author_bio: string;
  category: ArticleCategory;
  competition: string;
  tags: string[];
  teams: string[];
  published_at: string;
  read_time: number;
  featured: boolean;
  status: ArticleStatus;
  confidence_level: number | null;
  tactical_notes: string[];
  metrics_json: string;
  game_projection_json: string;
  recent_form_json: string;
  market_analysis_json: string;
  /** `undefined`: não mexe na imagem atual. `null`: nunca usado (o backend não tem endpoint de "remover imagem" — ver form). `File`: envia uma nova. */
  image?: File | null;
}
