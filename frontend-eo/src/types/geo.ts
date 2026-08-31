/** Espelha `apps.geo.models`/`serializers` — hierarquia País → Estado → Regional → Cidade → Bairro usada pela origem geográfica permanente (Liga). */

export type GeoStatus = "ativo" | "inativo";

export interface GeoPais {
  id: string;
  nome: string;
  codigo: string | null;
  ordem: number;
  status: GeoStatus;
}

export interface GeoEstado {
  id: string;
  pais: string;
  pais_nome: string;
  nome: string;
  codigo: string | null;
  ordem: number;
  status: GeoStatus;
}

export interface GeoRegional {
  id: string;
  estado: string;
  estado_nome: string;
  nome: string;
  codigo: string | null;
  ordem: number;
  status: GeoStatus;
}

export interface GeoCidade {
  id: string;
  regional: string;
  regional_nome: string;
  nome: string;
  codigo: string | null;
  ordem: number;
  status: GeoStatus;
}

export interface GeoBairro {
  id: string;
  cidade: string;
  cidade_nome: string;
  nome: string;
  codigo: string | null;
  ordem: number;
  status: GeoStatus;
}

/**
 * Campos aceitos por `POST /geo/{paises,estados,regionais,cidades,bairros}/`
 * — o campo do PAI (`pais`/`estado`/`regional`/`cidade`) muda de nome por
 * nível, então fica fora deste tipo comum e é passado à parte por quem
 * chama (ver `pages/admin/liga/GeografiaTab.tsx`).
 */
export interface GeoNodeFormInput {
  nome: string;
  codigo?: string;
  ordem?: number;
  status?: GeoStatus;
  pais?: string;
  estado?: string;
  regional?: string;
  cidade?: string;
}
