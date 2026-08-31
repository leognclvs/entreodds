/**
 * Forma COMPLETA de `apps.accounts.Profile` (`ProfileSerializer`, `fields =
 * "__all__"` mais os campos geo/`is_bot`) — usada pela página pública de
 * perfil e pela tela de Configurações. Diferente de `Profile` em
 * `hooks/useAuth.tsx`, que só tem o subconjunto usado pelo header/gate de
 * autenticação.
 */

export type ProfileVisibility = "public" | "members" | "private";

export interface SocialLinks {
  twitter?: string;
  instagram?: string;
  website?: string;
}

export interface ProfileFull {
  user: string;
  email: string;
  name: string;
  username: string;
  bio: string | null;
  avatar: string | null;
  banner: string | null;
  country: string | null;
  social_links: SocialLinks;
  visibility: ProfileVisibility;
  geo_pais: string | null;
  geo_estado: string | null;
  geo_regional: string | null;
  geo_cidade: string | null;
  geo_bairro: string | null;
  geo_origem_definida_em: string | null;
  is_bot: boolean;
  created_at: string;
}

/** Campos editáveis pelo próprio usuário — o resto (`user`, `email`, geo_*, `is_bot`, `created_at`) é `read_only` no serializer. */
export interface ProfileUpdateInput {
  name?: string;
  username?: string;
  bio?: string | null;
  banner?: string | null;
  country?: string | null;
  social_links?: SocialLinks;
  visibility?: ProfileVisibility;
}
