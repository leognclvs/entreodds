import { BarChart3, Megaphone, Pin, PinOff, Plus, Rss, Trash2, X } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";

import { UserSuggestions } from "@/components/social/UserSuggestions";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useAuth } from "@/hooks/useAuth";
import { useCreateFeedPost, useDeleteFeedPost, useFeedPosts, useUpdateFeedPost, useVoteFeedPoll } from "@/hooks/useFeed";
import { isAdminEmail } from "@/lib/adminAccess";
import type { FeedPost } from "@/types/social";

const campo = "w-full border border-stone-300 bg-paper px-3 py-2 text-sm text-stone-900 outline-none focus:border-stone-900";

function mensagemDeErro(err: unknown): string {
  const dados = (err as { response?: { data?: Record<string, unknown> } })?.response?.data;
  const texto = dados ? Object.values(dados).flat().join(" ") : "";
  return texto || "Não foi possível concluir. Tente novamente.";
}

/** Formulário do dono (staff): publica uma informação ou uma enquete para todos. */
function Compositor() {
  const criar = useCreateFeedPost();
  const [kind, setKind] = useState<"post" | "poll">("post");
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [imageUrl, setImageUrl] = useState("");
  const [opcoes, setOpcoes] = useState(["", ""]);
  const [encerra, setEncerra] = useState("");
  const [fixar, setFixar] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  async function publicar() {
    setErro(null);
    try {
      await criar.mutateAsync({
        kind, title: title.trim(), body: body.trim(), image_url: imageUrl.trim(), pinned: fixar,
        closes_at: kind === "poll" && encerra ? new Date(encerra).toISOString() : null,
        poll_options: kind === "poll" ? opcoes.map((o) => o.trim()).filter(Boolean) : undefined,
      });
      setTitle(""); setBody(""); setImageUrl(""); setOpcoes(["", ""]); setEncerra(""); setFixar(false);
    } catch (e) {
      setErro(mensagemDeErro(e));
    }
  }

  return (
    <section className="mb-8 border border-stone-300 bg-paper p-4">
      <div className="mb-3 flex gap-1 border border-stone-200 p-1 text-xs font-semibold">
        {([["post", "Postagem", Megaphone], ["poll", "Enquete", BarChart3]] as const).map(([id, rotulo, Icon]) => (
          <button key={id} type="button" onClick={() => setKind(id)}
            className={`flex flex-1 items-center justify-center gap-1.5 px-3 py-1.5 ${kind === id ? "bg-stone-900 text-paper" : "text-stone-500 hover:text-stone-900"}`}>
            <Icon className="h-3.5 w-3.5" /> {rotulo}
          </button>
        ))}
      </div>

      <label className="mb-1 block text-[10px] font-bold tracking-wider text-stone-400 uppercase" htmlFor="feed-titulo">
        {kind === "poll" ? "Pergunta" : "Título (opcional)"}
      </label>
      <input id="feed-titulo" className={`${campo} mb-3`} maxLength={160} value={title} onChange={(e) => setTitle(e.target.value)} />

      <label className="mb-1 block text-[10px] font-bold tracking-wider text-stone-400 uppercase" htmlFor="feed-texto">
        {kind === "poll" ? "Descrição (opcional)" : "Texto"}
      </label>
      <textarea id="feed-texto" className={`${campo} mb-3 min-h-24`} maxLength={4000} value={body} onChange={(e) => setBody(e.target.value)} />

      {kind === "poll" && (
        <div className="mb-3 space-y-2">
          <p className="text-[10px] font-bold tracking-wider text-stone-400 uppercase">Alternativas (2 a 10)</p>
          {opcoes.map((o, i) => (
            <div key={i} className="flex gap-2">
              <input className={campo} maxLength={120} placeholder={`Alternativa ${i + 1}`} aria-label={`Alternativa ${i + 1}`}
                value={o} onChange={(e) => setOpcoes(opcoes.map((x, j) => (j === i ? e.target.value : x)))} />
              {opcoes.length > 2 && (
                <button type="button" aria-label="Remover alternativa" onClick={() => setOpcoes(opcoes.filter((_, j) => j !== i))}
                  className="border border-stone-300 px-2 text-stone-500 hover:text-stone-900"><X className="h-4 w-4" /></button>
              )}
            </div>
          ))}
          {opcoes.length < 10 && (
            <button type="button" onClick={() => setOpcoes([...opcoes, ""])} className="flex items-center gap-1 text-xs font-semibold text-stone-600 hover:text-stone-900">
              <Plus className="h-3.5 w-3.5" /> Adicionar alternativa
            </button>
          )}
          <label className="block pt-1 text-[10px] font-bold tracking-wider text-stone-400 uppercase" htmlFor="feed-encerra">Encerra em (opcional)</label>
          <input id="feed-encerra" type="datetime-local" className={`${campo} max-w-xs`} value={encerra} onChange={(e) => setEncerra(e.target.value)} />
        </div>
      )}

      <label className="mb-1 block text-[10px] font-bold tracking-wider text-stone-400 uppercase" htmlFor="feed-imagem">Link de imagem (opcional)</label>
      <input id="feed-imagem" type="url" className={`${campo} mb-3`} placeholder="https://..." value={imageUrl} onChange={(e) => setImageUrl(e.target.value)} />

      {erro && <p className="mb-3 border border-red-200 bg-red-50 p-2 text-xs text-red-700">{erro}</p>}
      <div className="flex items-center justify-between gap-3">
        <label className="flex items-center gap-2 text-xs text-stone-600">
          <input type="checkbox" checked={fixar} onChange={(e) => setFixar(e.target.checked)} /> Fixar no topo
        </label>
        <button type="button" onClick={publicar} disabled={criar.isPending}
          className="bg-stone-900 px-5 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50">
          {criar.isPending ? "Publicando..." : "Publicar"}
        </button>
      </div>
    </section>
  );
}

function Enquete({ post }: { post: FeedPost }) {
  const { isAuthenticated } = useAuth();
  const votar = useVoteFeedPoll();
  const [erro, setErro] = useState<string | null>(null);
  const jaVotou = post.my_vote !== null;
  const mostrarResultado = jaVotou || post.closed || !isAuthenticated;

  async function escolher(optionId: string) {
    setErro(null);
    try {
      await votar.mutateAsync({ postId: post.id, optionId });
    } catch (e) {
      setErro(mensagemDeErro(e));
    }
  }

  return (
    <div className="mt-3 space-y-2">
      {post.options.map((o) => {
        const pct = post.total_votes ? Math.round((o.votes / post.total_votes) * 100) : 0;
        const minha = post.my_vote === o.id;
        const desabilitado = post.closed || !isAuthenticated || votar.isPending;
        return (
          <button key={o.id} type="button" disabled={desabilitado} onClick={() => escolher(o.id)}
            className={`relative block w-full overflow-hidden border px-3 py-2.5 text-left text-sm ${minha ? "border-stone-900" : "border-stone-300"} ${desabilitado ? "cursor-default" : "hover:border-stone-900"}`}>
            {mostrarResultado && <span aria-hidden className="absolute inset-y-0 left-0 bg-stone-200/70" style={{ width: `${pct}%` }} />}
            <span className="relative flex items-center justify-between gap-3">
              <span className={minha ? "font-bold text-stone-900" : "text-stone-800"}>{o.label}{minha ? " ✓" : ""}</span>
              {mostrarResultado && <span className="font-mono text-xs tabular-nums text-stone-500">{pct}% · {o.votes}</span>}
            </span>
          </button>
        );
      })}
      {erro && <p className="text-xs text-red-700">{erro}</p>}
      <p className="text-xs text-stone-400">
        {post.total_votes} {post.total_votes === 1 ? "voto" : "votos"}
        {post.closed ? " · enquete encerrada" : post.closes_at ? ` · encerra em ${new Date(post.closes_at).toLocaleString("pt-BR")}` : ""}
        {!isAuthenticated && !post.closed && <> · <Link to="/entrar" className="underline">entre para votar</Link></>}
        {jaVotou && !post.closed && " · você pode trocar o voto"}
      </p>
    </div>
  );
}

function Publicacao({ post, podeGerenciar }: { post: FeedPost; podeGerenciar: boolean }) {
  const apagar = useDeleteFeedPost();
  const atualizar = useUpdateFeedPost();

  return (
    <article className="border-b border-stone-200 py-5">
      <div className="mb-2 flex items-center justify-between gap-3 text-xs text-stone-400">
        <span className="flex items-center gap-2">
          {post.kind === "poll" ? <BarChart3 className="h-3.5 w-3.5" /> : <Megaphone className="h-3.5 w-3.5" />}
          {post.pinned && <span className="flex items-center gap-1 font-semibold text-stone-600"><Pin className="h-3 w-3" /> Fixado</span>}
          <span>{post.author_name} · {new Date(post.created_at).toLocaleString("pt-BR")}</span>
        </span>
        {podeGerenciar && (
          <span className="flex gap-1">
            <button type="button" aria-label={post.pinned ? "Desafixar" : "Fixar"} title={post.pinned ? "Desafixar" : "Fixar"}
              onClick={() => atualizar.mutate({ id: post.id, pinned: !post.pinned })} className="p-1 text-stone-400 hover:text-stone-900">
              {post.pinned ? <PinOff className="h-4 w-4" /> : <Pin className="h-4 w-4" />}
            </button>
            <button type="button" aria-label="Apagar" title="Apagar" disabled={apagar.isPending}
              onClick={() => { if (window.confirm("Apagar esta publicação?")) apagar.mutate(post.id); }} className="p-1 text-stone-400 hover:text-red-700">
              <Trash2 className="h-4 w-4" />
            </button>
          </span>
        )}
      </div>
      {post.title && <h3 className="font-serif text-xl font-bold text-stone-900">{post.title}</h3>}
      {post.body && <p className="mt-1 text-sm leading-relaxed whitespace-pre-line text-stone-700">{post.body}</p>}
      {post.image_url && <img src={post.image_url} alt="" loading="lazy" className="mt-3 max-h-96 w-full border border-stone-200 object-cover" />}
      {post.kind === "poll" && <Enquete post={post} />}
    </article>
  );
}

export default function Feed() {
  const { profile } = useAuth();
  const { data: posts, isLoading, isError } = useFeedPosts();
  const ehDono = isAdminEmail(profile?.email);

  return (
    <div className="mx-auto grid max-w-4xl gap-8 lg:grid-cols-[1fr_16rem]">
      <div>
        <div className="mb-6 flex items-center gap-2">
          <Rss className="h-5 w-5 text-stone-400" />
          <h2 className="font-serif text-2xl font-bold text-stone-900">Feed</h2>
        </div>

        {ehDono && <Compositor />}

        {isLoading ? (
          <LoadingState />
        ) : isError ? (
          <EmptyState title="Não foi possível carregar o Feed" description="Verifique a conexão e tente novamente em instantes." />
        ) : !posts || posts.length === 0 ? (
          <EmptyState title="Nada por aqui ainda" description="Avisos, informações e enquetes publicados no EntreOdds aparecem aqui." />
        ) : (
          <div>{posts.map((p) => <Publicacao key={p.id} post={p} podeGerenciar={ehDono} />)}</div>
        )}
      </div>

      <div>
        <UserSuggestions />
      </div>
    </div>
  );
}
