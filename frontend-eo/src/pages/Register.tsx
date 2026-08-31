import { isAxiosError } from "axios";
import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useAuth } from "@/hooks/useAuth";
import { useSiteConfig } from "@/hooks/useSiteConfig";
import { api } from "@/lib/api";

export default function Register() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const inviteCode = searchParams.get("convite") ?? "";

  const { data: siteConfig, isLoading: carregandoConfig } = useSiteConfig();

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setErro(null);
    setEnviando(true);
    try {
      await api.post("/accounts/register/", { name, email, password, invite_code: inviteCode || null });
      await login(email, password);
      navigate("/");
    } catch (error) {
      const mensagemInvite = isAxiosError(error) ? error.response?.data?.invite_code : undefined;
      setErro(
        typeof mensagemInvite === "string"
          ? mensagemInvite
          : Array.isArray(mensagemInvite)
            ? mensagemInvite[0]
            : "Não foi possível criar a conta. Verifique os dados e tente novamente.",
      );
    } finally {
      setEnviando(false);
    }
  }

  if (carregandoConfig) return <LoadingState label="Carregando..." />;

  if (siteConfig?.registrationInviteOnly && !inviteCode) {
    return (
      <div className="mx-auto max-w-md py-16">
        <EmptyState
          title="Cadastro fechado"
          description="No momento, o EntreOdds só aceita novos cadastros por convite. Peça um link de convite a quem já usa o site."
        />
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-sm py-8">
      <h1 className="mb-8 text-center font-serif text-3xl font-bold text-stone-900">Criar conta</h1>
      {inviteCode && <p className="mb-4 text-center text-xs font-semibold tracking-wider text-stone-500 uppercase">Cadastro por convite</p>}
      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="mb-1 block text-xs font-semibold tracking-wider text-stone-500 uppercase">Nome</label>
          <input
            type="text"
            value={name}
            onChange={(event) => setName(event.target.value)}
            className="w-full border border-stone-300 px-3 py-2 text-sm focus:border-stone-800 focus:outline-none"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-semibold tracking-wider text-stone-500 uppercase">Email</label>
          <input
            type="email"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            className="w-full border border-stone-300 px-3 py-2 text-sm focus:border-stone-800 focus:outline-none"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-semibold tracking-wider text-stone-500 uppercase">Senha</label>
          <input
            type="password"
            required
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            className="w-full border border-stone-300 px-3 py-2 text-sm focus:border-stone-800 focus:outline-none"
          />
        </div>
        {erro && <p className="text-sm text-red-600">{erro}</p>}
        <button
          type="submit"
          disabled={enviando}
          className="w-full bg-stone-900 py-2.5 text-sm font-semibold tracking-wider text-paper uppercase hover:bg-stone-800 disabled:opacity-50"
        >
          {enviando ? "Criando..." : "Criar conta"}
        </button>
      </form>
    </div>
  );
}
