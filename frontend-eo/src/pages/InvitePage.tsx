import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, XCircle } from "lucide-react";
import { Link, useParams } from "react-router-dom";

import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { api } from "@/lib/api";

/**
 * Rota `/convite/:code` — réplica de `src/pages/InvitePage.tsx` do projeto
 * original, adaptada de modal (`AuthModal` pré-preenchido) para página
 * própria, já que frontend-eo usa roteamento por página em vez de modais
 * de auth. Valida o código via `GET /accounts/invite-links/validate/` (o
 * único endpoint de convite público — nunca expõe os dados do convite) e,
 * se válido, encaminha para o cadastro com o código na query string.
 */
export default function InvitePage() {
  const { code = "" } = useParams<{ code: string }>();

  const { data, isLoading } = useQuery({
    queryKey: ["invite-valido", code],
    queryFn: async () => (await api.get<{ valid: boolean }>("/accounts/invite-links/validate/", { params: { code } })).data,
    enabled: code.length > 0,
  });

  if (isLoading) return <LoadingState label="Verificando convite..." />;

  if (!data?.valid) {
    return (
      <div className="mx-auto max-w-md py-16">
        <EmptyState icon={XCircle} title="Convite inválido" description="Este código de convite é inválido, expirou ou já foi utilizado." />
        <div className="mt-4 text-center">
          <Link to="/entrar" className="text-sm font-semibold text-stone-700 underline underline-offset-4 hover:text-stone-900">
            Ir para o login
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-md py-16">
      <EmptyState icon={CheckCircle2} title="Convite válido" description="Você foi convidado para o EntreOdds. Continue para criar sua conta." />
      <div className="mt-4 text-center">
        <Link
          to={`/cadastro?convite=${encodeURIComponent(code)}`}
          className="inline-block bg-stone-900 px-6 py-2.5 text-sm font-semibold tracking-wider text-paper uppercase hover:bg-stone-800"
        >
          Criar conta
        </Link>
      </div>
    </div>
  );
}
