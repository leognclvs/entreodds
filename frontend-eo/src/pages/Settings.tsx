import { AlertCircle, Bookmark, Camera, Check, ExternalLink, Globe, Lock, Save, ShoppingBag, Target, Trash2, Trophy, User, Wallet } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useAuth } from "@/hooks/useAuth";
import { useCancelSubscription, useMySubscription, useMyWallet } from "@/hooks/useBilling";
import { useChangePassword, useMyFullProfile, useUpdateMyAvatar, useUpdateMyBanner, useUpdateMyProfile } from "@/hooks/useProfile";
import { useSavedPosts, useUnsaveArticle } from "@/hooks/useTools";
import { articleUrl } from "@/lib/format";
import { legacyGamesEnabled, legacyPagesEnabled } from "@/config/productFeatures";
import type { ProfileVisibility } from "@/types/profile";

type Secao = "perfil" | "publico" | "senha" | "salvos" | "carteira" | "assinatura";

const ABA_POR_QUERY: Record<string, Secao> = {
  publico: "publico", senha: "senha", salvos: "salvos", carteira: "carteira", assinatura: "assinatura",
};

const ABAS: { id: Secao; label: string; icon: typeof User }[] = [
  { id: "perfil", label: "Perfil", icon: User },
  { id: "publico", label: "Perfil Público", icon: Globe },
  { id: "senha", label: "Senha", icon: Lock },
  { id: "salvos", label: "Artigos Salvos", icon: Bookmark },
  { id: "carteira", label: "Carteira", icon: Wallet },
  { id: "assinatura", label: "Assinatura", icon: Trophy },
];

/** "Minha Conta" — gerencia o PRÓPRIO cadastro (diferente de `Profile.tsx`, que é a vitrine pública de qualquer usuário, inclusive o próprio). */
export default function Settings() {
  const { isAuthenticated, isLoading } = useAuth();
  const [searchParams] = useSearchParams();
  const [secao, setSecao] = useState<Secao>(() => !legacyGamesEnabled && searchParams.get("tab") === "carteira" ? "perfil" : ABA_POR_QUERY[searchParams.get("tab") ?? ""] ?? "perfil");
  const perfil = useMyFullProfile();

  if (isLoading || perfil.isLoading) return <LoadingState />;

  if (!isAuthenticated) {
    return (
      <EmptyState icon={Lock} title="Faça login para continuar" description="Configurações exigem uma conta autenticada." />
    );
  }

  if (!perfil.data) return null;

  return (
    <div className="mx-auto max-w-4xl">
      <div className="mb-8">
        <h1 className="font-serif text-3xl font-bold text-stone-900">Minha Conta</h1>
        <p className="mt-1 text-sm text-stone-400">Gerencie seu perfil e preferências.</p>
      </div>

      <div className="grid grid-cols-1 gap-8 lg:grid-cols-[240px_1fr]">
        <aside>
          <nav className="overflow-hidden border border-stone-200 bg-paper">
            {ABAS.filter(item => legacyGamesEnabled || item.id !== "carteira").map(({ id, label, icon: Icon }) => (
              <button
                key={id}
                onClick={() => setSecao(id)}
                className={`flex w-full items-center gap-3 border-b border-stone-100 px-4 py-3 text-sm font-medium transition-colors last:border-b-0 ${
                  secao === id ? "bg-stone-900 text-paper" : "text-stone-600 hover:bg-stone-50"
                }`}
              >
                <Icon className="h-3.5 w-3.5 flex-shrink-0" /> {label}
              </button>
            ))}
          </nav>
          <Link
            to={`/perfil/${perfil.data.username}`}
            className="mt-2 flex items-center justify-between border border-stone-200 bg-paper px-4 py-3 text-xs font-semibold text-stone-600 hover:bg-stone-50"
          >
            <span>Ver meu perfil público</span>
            <ExternalLink className="h-3 w-3 text-stone-300" />
          </Link>
        </aside>

        <main>
          {secao === "perfil" && <SecaoPerfil profile={perfil.data} />}
          {secao === "publico" && <SecaoPerfilPublico profile={perfil.data} />}
          {secao === "senha" && <SecaoSenha />}
          {secao === "salvos" && <SecaoSalvos />}
          {legacyGamesEnabled && secao === "carteira" && <SecaoCarteira />}
          {secao === "assinatura" && <SecaoAssinatura />}
        </main>
      </div>
    </div>
  );
}

// ─── Perfil (nome, bio, avatar) ─────────────────────────────────────────────

function SecaoPerfil({ profile }: { profile: { name: string; bio: string | null; avatar: string | null; banner: string | null } }) {
  const [name, setName] = useState(profile.name);
  const [bio, setBio] = useState(profile.bio ?? "");
  const atualizar = useUpdateMyProfile();
  const enviarAvatar = useUpdateMyAvatar();
  const enviarBanner = useUpdateMyBanner();
  const inputRef = useRef<HTMLInputElement>(null);
  const bannerInputRef = useRef<HTMLInputElement>(null);
  const [preview, setPreview] = useState<string | null>(profile.avatar);
  const [bannerPreview, setBannerPreview] = useState<string | null>(profile.banner);

  useEffect(() => { setPreview(profile.avatar); }, [profile.avatar]);
  useEffect(() => { setBannerPreview(profile.banner); }, [profile.banner]);

  function handleAvatar(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setPreview(URL.createObjectURL(file));
    enviarAvatar.mutate(file, { onError: () => setPreview(profile.avatar) });
  }

  function handleBanner(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setBannerPreview(URL.createObjectURL(file));
    enviarBanner.mutate(file, { onError: () => setBannerPreview(profile.banner) });
  }

  function handleSave(e: React.FormEvent) {
    e.preventDefault();
    if (!name.trim()) return;
    atualizar.mutate({ name: name.trim(), bio: bio.trim() || null });
  }

  return (
    <div className="border border-stone-200 bg-paper">
      <div className="border-b border-stone-100 px-6 py-4">
        <h2 className="font-serif text-lg font-bold text-stone-900">Informações do Perfil</h2>
        <p className="mt-0.5 text-xs text-stone-400">Como você aparece no site para outros leitores.</p>
      </div>

      <div
        className="group relative aspect-[3/1] cursor-pointer overflow-hidden bg-gradient-to-br from-stone-800 to-stone-900"
        onClick={() => bannerInputRef.current?.click()}
      >
        {bannerPreview && <img src={bannerPreview} alt="" className="h-full w-full object-cover" />}
        <div className="absolute inset-0 flex items-center justify-center gap-1.5 bg-black/40 opacity-0 transition-opacity group-hover:opacity-100">
          <Camera className="h-4 w-4 text-white" />
          <span className="text-xs font-semibold text-white">{enviarBanner.isPending ? "Enviando..." : "Alterar capa"}</span>
        </div>
        <input ref={bannerInputRef} type="file" accept="image/jpeg,image/png,image/webp" className="hidden" onChange={handleBanner} />
      </div>

      <div className="space-y-5 p-6">
        <div className="flex items-center gap-4">
          <div
            className="group relative h-16 w-16 flex-shrink-0 cursor-pointer overflow-hidden rounded-full border-2 border-stone-200 bg-stone-100"
            onClick={() => inputRef.current?.click()}
          >
            {preview ? (
              <img src={preview} alt="" className="h-full w-full object-cover" />
            ) : (
              <div className="flex h-full w-full items-center justify-center font-serif text-lg font-bold text-stone-400">
                {name.slice(0, 2).toUpperCase()}
              </div>
            )}
            <div className="absolute inset-0 flex items-center justify-center bg-black/40 opacity-0 transition-opacity group-hover:opacity-100">
              <Camera className="h-4 w-4 text-white" />
            </div>
          </div>
          <div>
            <button type="button" onClick={() => inputRef.current?.click()} className="text-xs font-semibold text-stone-600 hover:text-stone-900">
              {enviarAvatar.isPending ? "Enviando..." : "Alterar foto"}
            </button>
            <input ref={inputRef} type="file" accept="image/jpeg,image/png,image/webp" className="hidden" onChange={handleAvatar} />
          </div>
        </div>

        <form onSubmit={handleSave} className="space-y-5">
          <FormField label="Nome de exibição">
            <input value={name} onChange={(e) => setName(e.target.value)} className={INPUT_CLASSES} placeholder="Seu nome" />
          </FormField>
          <FormField label="Bio">
            <textarea value={bio} onChange={(e) => setBio(e.target.value)} rows={3} maxLength={160} className={`${INPUT_CLASSES} resize-none`} placeholder="Uma frase curta sobre você…" />
            <p className="mt-0.5 text-right text-[10px] text-stone-400">{bio.length}/160</p>
          </FormField>
          <SaveButton pending={atualizar.isPending} success={atualizar.isSuccess} />
        </form>
      </div>
    </div>
  );
}

// ─── Perfil Público (username, banner, país, redes, visibilidade) ─────────

function SecaoPerfilPublico({
  profile,
}: {
  profile: { username: string; country: string | null; social_links: { twitter?: string; instagram?: string; website?: string }; visibility: ProfileVisibility };
}) {
  const [username, setUsername] = useState(profile.username);
  const [country, setCountry] = useState(profile.country ?? "");
  const [twitter, setTwitter] = useState(profile.social_links?.twitter ?? "");
  const [instagram, setInstagram] = useState(profile.social_links?.instagram ?? "");
  const [website, setWebsite] = useState(profile.social_links?.website ?? "");
  const [visibility, setVisibility] = useState<ProfileVisibility>(profile.visibility);
  const atualizar = useUpdateMyProfile();

  function handleSave(e: React.FormEvent) {
    e.preventDefault();
    const limpo = username.trim().toLowerCase().replace(/[^a-z0-9-]/g, "-");
    if (!limpo) return;
    atualizar.mutate({
      username: limpo,
      country: country.trim() || null,
      social_links: { twitter: twitter.trim(), instagram: instagram.trim(), website: website.trim() },
      visibility,
    });
  }

  return (
    <div className="border border-stone-200 bg-paper">
      <div className="flex items-center justify-between border-b border-stone-100 px-6 py-4">
        <div>
          <h2 className="font-serif text-lg font-bold text-stone-900">Perfil Público</h2>
          <p className="mt-0.5 text-xs text-stone-400">Visível em /perfil/{profile.username}</p>
        </div>
        <Link to={`/perfil/${profile.username}`} className="inline-flex items-center gap-1.5 text-xs font-semibold text-stone-500 hover:text-stone-900">
          Ver perfil <ExternalLink className="h-3 w-3" />
        </Link>
      </div>
      <form onSubmit={handleSave} className="space-y-5 p-6">
        <FormField label="Nome de usuário">
          <div className="flex items-center gap-1.5">
            <span className="text-sm text-stone-400">/perfil/</span>
            <input value={username} onChange={(e) => setUsername(e.target.value)} className={`flex-1 ${INPUT_CLASSES}`} />
          </div>
        </FormField>
        <FormField label="País">
          <input value={country} onChange={(e) => setCountry(e.target.value)} placeholder="Brasil" className={INPUT_CLASSES} />
        </FormField>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <FormField label="Twitter">
            <input value={twitter} onChange={(e) => setTwitter(e.target.value)} placeholder="https://twitter.com/..." className={INPUT_CLASSES} />
          </FormField>
          <FormField label="Instagram">
            <input value={instagram} onChange={(e) => setInstagram(e.target.value)} placeholder="https://instagram.com/..." className={INPUT_CLASSES} />
          </FormField>
          <FormField label="Site">
            <input value={website} onChange={(e) => setWebsite(e.target.value)} placeholder="https://..." className={INPUT_CLASSES} />
          </FormField>
        </div>
        <FormField label="Visibilidade do perfil">
          <div className="flex flex-wrap gap-2">
            {([
              { value: "public", label: "Público" },
              { value: "members", label: "Só usuários logados" },
              { value: "private", label: "Privado" },
            ] as const).map((opt) => (
              <button
                key={opt.value}
                type="button"
                onClick={() => setVisibility(opt.value)}
                className={`px-3 py-2 text-xs font-semibold transition-colors ${
                  visibility === opt.value ? "bg-stone-800 text-paper" : "border border-stone-200 text-stone-600 hover:border-stone-400"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </FormField>
        <SaveButton pending={atualizar.isPending} success={atualizar.isSuccess} />
      </form>
    </div>
  );
}

// ─── Senha ──────────────────────────────────────────────────────────────────

function SecaoSenha() {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [erro, setErro] = useState("");
  const trocar = useChangePassword();

  function handleSave(e: React.FormEvent) {
    e.preventDefault();
    setErro("");
    if (next !== confirm) { setErro("As senhas não coincidem."); return; }
    trocar.mutate(
      { current_password: current, new_password: next },
      {
        onSuccess: () => { setCurrent(""); setNext(""); setConfirm(""); },
        onError: (err) => {
          const detail = (err as { response?: { data?: Record<string, string[]> } })?.response?.data;
          setErro(detail?.current_password?.[0] ?? detail?.new_password?.[0] ?? "Não foi possível trocar a senha.");
        },
      },
    );
  }

  return (
    <div className="border border-stone-200 bg-paper">
      <div className="border-b border-stone-100 px-6 py-4">
        <h2 className="font-serif text-lg font-bold text-stone-900">Alterar Senha</h2>
        <p className="mt-0.5 text-xs text-stone-400">Use uma senha forte e única para proteger sua conta.</p>
      </div>
      <form onSubmit={handleSave} className="space-y-5 p-6">
        <FormField label="Senha atual">
          <input type="password" value={current} onChange={(e) => setCurrent(e.target.value)} required autoComplete="current-password" className={INPUT_CLASSES} />
        </FormField>
        <FormField label="Nova senha">
          <input type="password" value={next} onChange={(e) => setNext(e.target.value)} required autoComplete="new-password" className={INPUT_CLASSES} />
        </FormField>
        <FormField label="Confirmar nova senha">
          <input type="password" value={confirm} onChange={(e) => setConfirm(e.target.value)} required autoComplete="new-password" className={INPUT_CLASSES} />
        </FormField>
        {erro && (
          <div className="flex items-center gap-2 border border-red-200 bg-red-50 px-3 py-2 text-xs font-medium text-red-600">
            <AlertCircle className="h-3.5 w-3.5 flex-shrink-0" /> {erro}
          </div>
        )}
        <SaveButton pending={trocar.isPending} success={trocar.isSuccess} label="Atualizar senha" />
      </form>
    </div>
  );
}

// ─── Artigos Salvos ─────────────────────────────────────────────────────────

function SecaoSalvos() {
  const { data: posts, isLoading } = useSavedPosts();
  const remover = useUnsaveArticle();

  return (
    <div className="border border-stone-200 bg-paper">
      <div className="flex items-center justify-between border-b border-stone-100 px-6 py-4">
        <div>
          <h2 className="font-serif text-lg font-bold text-stone-900">Artigos Salvos</h2>
          <p className="mt-0.5 text-xs text-stone-400">Posts guardados para ler depois.</p>
        </div>
        {(posts?.length ?? 0) > 0 && <span className="bg-stone-100 px-2 py-0.5 text-xs font-semibold text-stone-600">{posts!.length}</span>}
      </div>

      {isLoading && <LoadingState />}

      {!isLoading && (posts?.length ?? 0) === 0 && (
        <EmptyState icon={Bookmark} title="Nenhum artigo salvo ainda" description="Use o ícone de marcador em qualquer artigo para salvá-lo aqui." />
      )}

      {!isLoading && (posts?.length ?? 0) > 0 && (
        <ul className="divide-y divide-stone-100">
          {posts!.map((post) => (
            <li key={post.id} className="flex items-center gap-4 px-6 py-4 hover:bg-stone-50">
              {post.article_image_url ? (
                <img src={post.article_image_url} alt="" className="h-16 w-16 flex-shrink-0 border border-stone-100 object-cover" />
              ) : (
                <div className="flex h-16 w-16 flex-shrink-0 items-center justify-center bg-stone-100">
                  <Bookmark className="h-4 w-4 text-stone-300" />
                </div>
              )}
              <div className="min-w-0 flex-1">
                <Link to={articleUrl(post.article_slug)} className="line-clamp-2 text-sm font-semibold leading-snug text-stone-900 hover:underline">
                  {post.article_title}
                </Link>
                <p className="mt-1.5 text-[10px] text-stone-400">Salvo em {new Date(post.saved_at).toLocaleDateString("pt-BR")}</p>
              </div>
              <button onClick={() => remover.mutate(post.id)} className="flex-shrink-0 p-1.5 text-stone-400 hover:text-red-600" title="Remover">
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

// ─── Carteira (Tackle) ──────────────────────────────────────────────────────

function SecaoCarteira() {
  const { data: carteira, isLoading } = useMyWallet();

  return (
    <div className="space-y-4">
      {legacyGamesEnabled && (
      <div className="border border-stone-200 bg-paper p-5">
        <p className="text-[10px] font-semibold tracking-wide text-stone-400 uppercase">Saldo de Tackle</p>
        {isLoading ? <LoadingState /> : <p className="font-serif text-3xl font-bold text-stone-900">{carteira?.balance ?? 0}</p>}
      </div>
      )}
      <div className="border border-stone-200 bg-paper p-5">
        <h3 className="mb-4 font-serif text-base font-bold text-stone-900">Atividades</h3>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          {legacyPagesEnabled && (
          <Link to="/comunidade" className="group flex items-center gap-3 border border-stone-200 p-3 transition-colors hover:border-stone-400 hover:bg-stone-50">
            <div className="flex h-9 w-9 flex-shrink-0 items-center justify-center border border-amber-100 bg-amber-50">
              <Trophy className="h-4 w-4 text-amber-600" />
            </div>
            <div>
              <p className="text-xs font-bold text-stone-900">Ranking</p>
              <p className="text-[10px] text-stone-400">Ver classificação</p>
            </div>
            <ExternalLink className="ml-auto h-3 w-3 flex-shrink-0 text-stone-300 group-hover:text-stone-500" />
          </Link>
          )}
          <Link to="/loja" className="group flex items-center gap-3 border border-stone-200 p-3 transition-colors hover:border-stone-400 hover:bg-stone-50">
            <div className="flex h-9 w-9 flex-shrink-0 items-center justify-center border border-amber-100 bg-amber-50">
              <ShoppingBag className="h-4 w-4 text-amber-600" />
            </div>
            <div>
              <p className="text-xs font-bold text-stone-900">Loja</p>
              <p className="text-[10px] text-stone-400">Trocar Tackle por itens</p>
            </div>
            <ExternalLink className="ml-auto h-3 w-3 flex-shrink-0 text-stone-300 group-hover:text-stone-500" />
          </Link>
        </div>
      </div>
    </div>
  );
}

// ─── Assinatura ─────────────────────────────────────────────────────────────

function SecaoAssinatura() {
  const { data: assinatura, isLoading } = useMySubscription();
  const cancelar = useCancelSubscription();

  if (isLoading) return <LoadingState />;

  if (!assinatura) {
    return (
      <div className="border border-stone-200 bg-paper p-6 text-center">
        <Target className="mx-auto mb-3 h-8 w-8 text-stone-300" />
        <p className="text-sm font-medium text-stone-600">Você está no plano Gratuito.</p>
        <Link to="/premium" className="mt-4 inline-block bg-stone-900 px-4 py-2 text-xs font-semibold uppercase tracking-wide text-paper hover:bg-stone-700">
          Conhecer o Premium
        </Link>
      </div>
    );
  }

  return (
    <div className="border border-stone-200 bg-paper p-6">
      <h2 className="mb-4 font-serif text-lg font-bold text-stone-900">Assinatura Premium</h2>
      <div className="space-y-2 text-sm">
        <div className="flex justify-between border-b border-stone-100 pb-2">
          <span className="text-stone-400">Status</span>
          <span className="font-semibold text-stone-900 capitalize">{assinatura.status}</span>
        </div>
        {assinatura.renewal_at && (
          <div className="flex justify-between border-b border-stone-100 pb-2">
            <span className="text-stone-400">Próxima renovação</span>
            <span className="font-semibold text-stone-900">{new Date(assinatura.renewal_at).toLocaleDateString("pt-BR")}</span>
          </div>
        )}
        {!assinatura.renewal_at && !assinatura.expires_at && assinatura.status === "active" && (
          <div className="flex justify-between border-b border-stone-100 pb-2">
            <span className="text-stone-400">Validade</span>
            <span className="font-semibold text-emerald-700">Para sempre</span>
          </div>
        )}
        {assinatura.cancel_at_period_end && (
          <p className="text-xs text-amber-700">Cancelamento agendado — ativa até {assinatura.expires_at ? new Date(assinatura.expires_at).toLocaleDateString("pt-BR") : "o fim do período"}.</p>
        )}
      </div>
      {!assinatura.cancel_at_period_end && assinatura.status === "active" && (
        <button
          onClick={() => cancelar.mutate()}
          disabled={cancelar.isPending}
          className="mt-4 text-xs font-semibold text-red-600 hover:underline disabled:opacity-50"
        >
          {cancelar.isPending ? "Cancelando..." : "Cancelar assinatura"}
        </button>
      )}
    </div>
  );
}

// ─── Primitivas compartilhadas ──────────────────────────────────────────────

const INPUT_CLASSES = "w-full border border-stone-300 bg-paper px-3 py-2.5 text-sm text-stone-900 focus:border-stone-600 focus:outline-none";

function FormField({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <label className="mb-1.5 block text-[10px] font-semibold tracking-wide text-stone-500 uppercase">{label}</label>
      {children}
    </div>
  );
}

function SaveButton({ pending, success, label = "Salvar alterações" }: { pending: boolean; success: boolean; label?: string }) {
  return (
    <button
      type="submit"
      disabled={pending}
      className={`inline-flex items-center gap-2 px-5 py-2.5 text-sm font-semibold transition-colors disabled:opacity-60 ${
        success ? "bg-emerald-700 text-white" : "bg-stone-900 text-paper hover:bg-stone-700"
      }`}
    >
      {success ? (
        <>
          <Check className="h-3.5 w-3.5" /> Salvo
        </>
      ) : pending ? (
        "Salvando..."
      ) : (
        <>
          <Save className="h-3.5 w-3.5" /> {label}
        </>
      )}
    </button>
  );
}
