import { ChevronDown, ChevronRight } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useAuthors, useCreateArticle, useUpdateArticle } from "@/hooks/useAdminArticles";
import { useArticle } from "@/hooks/useArticles";
import { slugify } from "@/lib/format";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";
import type { ArticleCategory, ArticleFormInput, ArticleStatus } from "@/types/article";

const CATEGORIAS: { id: ArticleCategory; label: string }[] = [
  { id: "noticia", label: "Notícia" },
  { id: "analise", label: "Análise" },
  { id: "estatisticas", label: "Estatísticas" },
  { id: "odds", label: "Probabilidades" },
];

const STATUSES: { id: ArticleStatus; label: string }[] = [
  { id: "rascunho", label: "Rascunho" },
  { id: "publicado", label: "Publicado" },
  { id: "arquivado", label: "Arquivado" },
];

/** ISO da API → valor aceito por `<input type="datetime-local">` (sem timezone, minuto de precisão). */
function paraDatetimeLocal(iso: string): string {
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function valorInicial(): ArticleFormInput {
  return {
    slug: "",
    title: "",
    subtitle: "",
    summary: "",
    content: "",
    author: "",
    author_fk: null,
    author_bio: "",
    category: "noticia",
    competition: "",
    tags: [],
    teams: [],
    published_at: paraDatetimeLocal(new Date().toISOString()),
    read_time: 5,
    featured: false,
    is_premium: false,
    status: "rascunho",
    confidence_level: null,
    tactical_notes: [],
    metrics_json: "",
    game_projection_json: "",
    recent_form_json: "",
    market_analysis_json: "",
  };
}

/** `undefined`/`null`/objeto vazio → string vazia no textarea; senão, JSON formatado (2 espaços) para ficar legível. */
function paraJsonTexto(valor: unknown): string {
  if (valor == null) return "";
  if (typeof valor === "object" && Object.keys(valor as object).length === 0) return "";
  return JSON.stringify(valor, null, 2);
}

/** Formulário de criação/edição de artigo — mesma tela para os dois casos (`slugParam` presente = edição). */
export default function AdminArticleForm() {
  const { slug: slugParam } = useParams<{ slug: string }>();
  const editando = Boolean(slugParam);
  const navigate = useNavigate();

  const { data: existente, isLoading: carregandoExistente } = useArticle(slugParam);
  const { data: autores } = useAuthors();
  const criar = useCreateArticle();
  const atualizar = useUpdateArticle();

  const [form, setForm] = useState<ArticleFormInput>(valorInicial);
  const [slugEditadoManualmente, setSlugEditadoManualmente] = useState(false);
  const [avancadoAberto, setAvancadoAberto] = useState(false);

  /** Notícia/Análise têm a URL nova `football/{categoria}/{competição}/{nº}` — só elas; Estatísticas/Odds continuam só com `/artigo/{slug}` (ver `apps.content.models.Article.save`). */
  const usaUrlNova = form.category === "noticia" || form.category === "analise";
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    if (!existente) return;
    setForm({
      slug: existente.slug,
      title: existente.title,
      subtitle: existente.subtitle,
      summary: existente.summary,
      content: existente.content,
      author: existente.author,
      author_fk: existente.author_fk,
      author_bio: existente.author_bio ?? "",
      category: existente.category,
      competition: existente.competition,
      tags: existente.tags,
      teams: existente.teams,
      published_at: paraDatetimeLocal(existente.published_at),
      read_time: existente.read_time,
      featured: existente.featured,
      is_premium: existente.is_premium ?? false,
      status: existente.status,
      confidence_level: existente.confidence_level,
      tactical_notes: existente.tactical_notes ?? [],
      metrics_json: paraJsonTexto(existente.metrics),
      game_projection_json: paraJsonTexto(existente.game_projection),
      recent_form_json: paraJsonTexto(existente.recent_form),
      market_analysis_json: paraJsonTexto(existente.market_analysis),
    });
  }, [existente]);

  function atualizarCampo<K extends keyof ArticleFormInput>(campo: K, valor: ArticleFormInput[K]) {
    setForm((f) => ({ ...f, [campo]: valor }));
  }

  function aoMudarTitulo(titulo: string) {
    atualizarCampo("title", titulo);
    if (!editando && !slugEditadoManualmente) {
      atualizarCampo("slug", slugify(titulo));
    }
  }

  function aoSelecionarAutor(authorId: string) {
    if (!authorId) {
      atualizarCampo("author_fk", null);
      return;
    }
    const autor = (autores ?? []).find((a) => a.id === authorId);
    setForm((f) => ({
      ...f,
      author_fk: authorId,
      author: autor?.name ?? f.author,
      author_bio: autor?.bio || f.author_bio,
    }));
  }

  async function aoSubmeter(e: React.FormEvent) {
    e.preventDefault();
    setErro(null);

    const payload: ArticleFormInput = {
      ...form,
      published_at: new Date(form.published_at).toISOString(),
    };

    try {
      if (editando && slugParam) {
        await atualizar.mutateAsync({ slug: slugParam, input: payload });
      } else {
        await criar.mutateAsync(payload);
      }
      navigate("/admin/conteudo");
    } catch (err) {
      if (err instanceof Error && !(err as Error & { response?: unknown }).response) {
        // Erro de `converterCamposAvancados` (JSON inválido em algum campo avançado) — mensagem já é amigável.
        setErro(err.message);
        return;
      }
      const detalhe = (err as { response?: { data?: Record<string, unknown> } })?.response?.data;
      setErro(detalhe ? JSON.stringify(detalhe) : "Não foi possível salvar o artigo.");
    }
  }

  if (editando && carregandoExistente) return <LoadingState />;
  if (editando && !carregandoExistente && !existente) return <EmptyState title="Artigo não encontrado" />;

  const salvando = criar.isPending || atualizar.isPending;

  return (
    <div className="mx-auto max-w-3xl">
      <div className="mb-6 flex items-center justify-between">
        <div>
          <h2 className="font-serif text-2xl font-bold text-stone-900">{editando ? "Editar Artigo" : "Novo Artigo"}</h2>
          <p className="text-sm text-stone-500">{editando ? form.title : "Preencha os campos abaixo para publicar."}</p>
        </div>
        <Link to="/admin/conteudo" className="text-sm font-semibold text-stone-500 hover:text-stone-900">
          ← Voltar
        </Link>
      </div>

      <form onSubmit={aoSubmeter} className="space-y-5">
        <div>
          <label className={classeLabel}>Título</label>
          <input required className={classeInput} value={form.title} onChange={(e) => aoMudarTitulo(e.target.value)} />
          {!editando && (
            <p className="mt-1.5 text-xs text-stone-400">
              {usaUrlNova ? (
                <>
                  URL: <span className="font-mono text-stone-600">/football/{form.category === "noticia" ? "news" : "analysis"}/{form.competition ? slugify(form.competition) : "{competição}"}/nº</span>
                  {" — o nº é atribuído automaticamente ao salvar"}
                </>
              ) : (
                <>
                  URL: <span className="font-mono text-stone-600">/artigo/{form.slug || "— digite o título acima —"}</span>
                </>
              )}
              {!slugEditadoManualmente && (
                <>
                  {" · "}
                  <button type="button" onClick={() => setSlugEditadoManualmente(true)} className="underline hover:text-stone-700">
                    editar slug
                  </button>
                </>
              )}
            </p>
          )}
        </div>

        <div className="grid gap-5 sm:grid-cols-2">
          {(editando || slugEditadoManualmente) && (
            <div>
              <label className={classeLabel}>{usaUrlNova ? "Slug (identificador interno)" : "Slug (URL do artigo)"}</label>
              <input
                required
                className={classeInput}
                value={form.slug}
                disabled={editando}
                onChange={(e) => atualizarCampo("slug", slugify(e.target.value))}
              />
            </div>
          )}
          <div>
            <label className={classeLabel}>Autor cadastrado (opcional)</label>
            <select className={classeInput} value={form.author_fk ?? ""} onChange={(e) => aoSelecionarAutor(e.target.value)}>
              <option value="">— Sem vínculo (texto livre abaixo) —</option>
              {(autores ?? []).map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name}{a.role ? ` — ${a.role}` : ""}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="grid gap-5 sm:grid-cols-2">
          <div>
            <label className={classeLabel}>Nome do autor (exibido no artigo)</label>
            <input className={classeInput} value={form.author} onChange={(e) => atualizarCampo("author", e.target.value)} />
          </div>
          <div>
            <label className={classeLabel}>Bio do autor (opcional)</label>
            <input className={classeInput} value={form.author_bio} onChange={(e) => atualizarCampo("author_bio", e.target.value)} />
          </div>
        </div>

        <div>
          <label className={classeLabel}>Subtítulo</label>
          <input className={classeInput} value={form.subtitle} onChange={(e) => atualizarCampo("subtitle", e.target.value)} />
        </div>

        <div>
          <label className={classeLabel}>Resumo (usado nos cards de listagem)</label>
          <textarea
            className={classeInput}
            rows={2}
            value={form.summary}
            onChange={(e) => atualizarCampo("summary", e.target.value)}
          />
        </div>

        <div>
          <label className={classeLabel}>Conteúdo (Markdown)</label>
          <textarea
            required
            className={`${classeInput} font-mono text-xs`}
            rows={14}
            value={form.content}
            onChange={(e) => atualizarCampo("content", e.target.value)}
          />
        </div>

        <div className="grid gap-5 sm:grid-cols-3">
          <div>
            <label className={classeLabel}>Categoria</label>
            <select
              className={classeInput}
              value={form.category}
              onChange={(e) => atualizarCampo("category", e.target.value as ArticleCategory)}
            >
              {CATEGORIAS.map((c) => (
                <option key={c.id} value={c.id}>{c.label}</option>
              ))}
            </select>
          </div>
          <div>
            <label className={classeLabel}>Status</label>
            <select
              className={classeInput}
              value={form.status}
              onChange={(e) => atualizarCampo("status", e.target.value as ArticleStatus)}
            >
              {STATUSES.map((s) => (
                <option key={s.id} value={s.id}>{s.label}</option>
              ))}
            </select>
          </div>
          <div>
            <label className={classeLabel}>Tempo de leitura (min)</label>
            <input
              type="number"
              min={1}
              className={classeInput}
              value={form.read_time}
              onChange={(e) => atualizarCampo("read_time", Number(e.target.value))}
            />
          </div>
        </div>

        <div className="grid gap-5 sm:grid-cols-2">
          <div>
            <label className={classeLabel}>Competição relacionada</label>
            <input className={classeInput} value={form.competition} onChange={(e) => atualizarCampo("competition", e.target.value)} />
          </div>
          <div>
            <label className={classeLabel}>
              Data de publicação
              {new Date(form.published_at) > new Date() && (
                <span className="ml-2 bg-blue-100 px-1.5 py-0.5 text-[10px] font-bold text-blue-800 normal-case">Agendado</span>
              )}
            </label>
            <input
              type="datetime-local"
              required
              className={classeInput}
              value={form.published_at}
              onChange={(e) => atualizarCampo("published_at", e.target.value)}
            />
          </div>
        </div>

        <div className="grid gap-5 sm:grid-cols-2">
          <div>
            <label className={classeLabel}>Tags (separadas por vírgula)</label>
            <input
              className={classeInput}
              value={form.tags.join(", ")}
              onChange={(e) => atualizarCampo("tags", e.target.value.split(",").map((t) => t.trim()).filter(Boolean))}
            />
          </div>
          <div>
            <label className={classeLabel}>Times citados (separados por vírgula)</label>
            <input
              className={classeInput}
              value={form.teams.join(", ")}
              onChange={(e) => atualizarCampo("teams", e.target.value.split(",").map((t) => t.trim()).filter(Boolean))}
            />
          </div>
        </div>

        <div>
          <label className={classeLabel}>Imagem de capa</label>
          {existente?.image && !form.image && (
            <img src={existente.image} alt="" className="mb-2 h-32 w-full max-w-xs object-cover" />
          )}
          <input
            type="file"
            accept="image/*"
            className="text-sm text-stone-600"
            onChange={(e) => atualizarCampo("image", e.target.files?.[0] ?? null)}
          />
        </div>

        <label className="flex items-center gap-2 text-sm font-semibold text-stone-700">
          <input
            type="checkbox"
            className="h-4 w-4 accent-stone-900"
            checked={form.featured}
            onChange={(e) => atualizarCampo("featured", e.target.checked)}
          />
          Destacar na Home
        </label>
        <label className="flex items-center gap-2 text-sm font-semibold text-stone-700"><input type="checkbox" checked={form.is_premium ?? false} onChange={e => atualizarCampo('is_premium', e.target.checked)} />Análise exclusiva Premium (resumo público)</label>

        <div className="border border-stone-200">
          <button
            type="button"
            onClick={() => setAvancadoAberto((v) => !v)}
            className="flex w-full items-center gap-2 px-4 py-3 text-left hover:bg-stone-50"
          >
            {avancadoAberto ? <ChevronDown size={15} className="text-stone-400" /> : <ChevronRight size={15} className="text-stone-400" />}
            <span className="font-serif font-bold text-stone-900">Análise Avançada (opcional)</span>
            <span className="ml-auto text-[10px] tracking-wider text-stone-400 uppercase">Prévia de jogo / confiança / projeção</span>
          </button>

          {avancadoAberto && (
            <div className="space-y-5 border-t border-stone-200 px-4 py-4">
              <div>
                <label className={classeLabel}>Nível de confiança da análise (0–100)</label>
                <div className="flex items-center gap-3">
                  <input
                    type="range"
                    min={0}
                    max={100}
                    className="flex-1 accent-stone-900"
                    value={form.confidence_level ?? 0}
                    onChange={(e) => atualizarCampo("confidence_level", Number(e.target.value))}
                  />
                  <input
                    type="number"
                    min={0}
                    max={100}
                    className={`${classeInput} w-20`}
                    value={form.confidence_level ?? ""}
                    placeholder="—"
                    onChange={(e) => atualizarCampo("confidence_level", e.target.value === "" ? null : Number(e.target.value))}
                  />
                </div>
              </div>

              <div>
                <label className={classeLabel}>Notas táticas (uma por linha)</label>
                <textarea
                  className={classeInput}
                  rows={3}
                  value={form.tactical_notes.join("\n")}
                  onChange={(e) => atualizarCampo("tactical_notes", e.target.value.split("\n").map((l) => l.trim()).filter(Boolean))}
                />
              </div>

              {[
                { campo: "metrics_json" as const, label: "Métricas livres (objeto JSON, ex.: {\"posse_esperada\": \"55%\"})" },
                { campo: "game_projection_json" as const, label: "Projeção do confronto (objeto JSON)" },
                { campo: "recent_form_json" as const, label: "Forma recente dos times (objeto JSON)" },
                { campo: "market_analysis_json" as const, label: "Análise de mercado/odds (objeto JSON)" },
              ].map(({ campo, label }) => (
                <div key={campo}>
                  <label className={classeLabel}>{label}</label>
                  <textarea
                    className={`${classeInput} font-mono text-xs`}
                    rows={4}
                    placeholder="{}"
                    value={form[campo]}
                    onChange={(e) => atualizarCampo(campo, e.target.value)}
                  />
                </div>
              ))}
            </div>
          )}
        </div>

        {erro && <p className="border border-red-300 bg-red-50 p-3 text-xs text-red-700">{erro}</p>}

        <div className="flex items-center gap-3 border-t border-stone-200 pt-5">
          <button
            type="submit"
            disabled={salvando}
            className="bg-stone-900 px-5 py-2.5 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50"
          >
            {salvando ? "Salvando..." : editando ? "Salvar alterações" : "Criar artigo"}
          </button>
          <Link to="/admin/conteudo" className="text-sm font-semibold text-stone-500 hover:text-stone-900">
            Cancelar
          </Link>
        </div>
      </form>
    </div>
  );
}
