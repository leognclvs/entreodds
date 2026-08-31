import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";
import type { Article, ArticleFormInput, Author, AuthorFormInput } from "@/types/article";

interface Pagina<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

/** Autores editoriais cadastrados — alimenta o seletor de autor do formulário de artigo (autopreenche `author`/`author_bio` a partir de um `Author` estruturado, sem impedir texto livre pra quem não tem cadastro). */
export function useAuthors() {
  return useQuery({
    queryKey: ["authors"],
    queryFn: async () => (await api.get<Pagina<Author>>("/content/authors/")).data.results,
  });
}

/** Imagem SEMPRE numa requisição multipart separada dos demais campos — mesmo padrão de `useAdminCatalog.ts`. */
async function enviarAvatarAutor(id: string, image: File): Promise<Author> {
  const formData = new FormData();
  formData.append("avatar", image);
  const { data } = await api.patch<Author>(`/content/authors/${id}/`, formData);
  return data;
}

export function useCreateAuthor() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: AuthorFormInput) => {
      const { image, ...campos } = input;
      const { data } = await api.post<Author>("/content/authors/", campos);
      return image ? enviarAvatarAutor(data.id, image) : data;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["authors"] }),
  });
}

export function useUpdateAuthor() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, input }: { id: string; input: AuthorFormInput }) => {
      const { image, ...campos } = input;
      const { data } = await api.patch<Author>(`/content/authors/${id}/`, campos);
      return image ? enviarAvatarAutor(data.id, image) : data;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["authors"] }),
  });
}

export function useDeleteAuthor() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await api.delete(`/content/authors/${id}/`);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["authors"] }),
  });
}

/**
 * Converte os 4 campos "avançados" (guardados como texto JSON no formulário
 * — ver docstring de `ArticleFormInput`) de volta para objetos/arrays antes
 * de mandar pro backend. Lança um erro com mensagem amigável se algum dos
 * textos não for JSON válido, para o formulário conseguir mostrar qual
 * campo está errado em vez de um erro genérico do backend.
 */
function converterCamposAvancados(input: ArticleFormInput) {
  const { metrics_json, game_projection_json, recent_form_json, market_analysis_json, ...resto } = input;

  function parsear(texto: string, nomeCampo: string): unknown {
    if (!texto.trim()) return null;
    try {
      return JSON.parse(texto);
    } catch {
      throw new Error(`JSON inválido em "${nomeCampo}" — verifique a sintaxe.`);
    }
  }

  return {
    ...resto,
    metrics: parsear(metrics_json, "Métricas") ?? {},
    game_projection: parsear(game_projection_json, "Projeção do Confronto"),
    recent_form: parsear(recent_form_json, "Forma Recente"),
    market_analysis: parsear(market_analysis_json, "Análise de Mercado"),
  };
}

/**
 * Envia a imagem em uma requisição SEPARADA, multipart, só com o campo
 * `image` — nunca junto dos campos JSON (`tags`/`teams`/`metrics`...).
 * Motivo: o `JSONField` do DRF, em uma request multipart, recebe o valor
 * como STRING crua (o parser multipart não faz `json.loads` sozinho) e
 * `to_internal_value` (com `binary=False`, o padrão) só VALIDA que a
 * string seria serializável, sem convertê-la de volta pra lista — o
 * resultado ia falhar a validação de `apps.content.serializers.
 * ArticleDetailSerializer.validate_tags` ("deve ser uma lista de
 * strings"). Mandando a imagem à parte, os campos JSON sempre viajam como
 * JSON de verdade (`application/json`), sem esse problema.
 */
async function enviarImagem(slug: string, image: File): Promise<Article> {
  const formData = new FormData();
  formData.append("image", image);
  const { data } = await api.patch<Article>(`/content/articles/${slug}/`, formData);
  return data;
}

export function useCreateArticle() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: ArticleFormInput) => {
      const { image, ...campos } = converterCamposAvancados(input);
      const { data } = await api.post<Article>("/content/articles/", campos);
      return image ? enviarImagem(data.slug, image) : data;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["articles"] }),
  });
}

export function useUpdateArticle() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ slug, input }: { slug: string; input: ArticleFormInput }) => {
      const { image, ...campos } = converterCamposAvancados(input);
      const { data } = await api.patch<Article>(`/content/articles/${slug}/`, campos);
      return image ? enviarImagem(data.slug, image) : data;
    },
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ["articles"] });
      queryClient.invalidateQueries({ queryKey: ["article", data.slug] });
    },
  });
}

export function useDeleteArticle() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (slug: string) => {
      await api.delete(`/content/articles/${slug}/`);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["articles"] }),
  });
}
