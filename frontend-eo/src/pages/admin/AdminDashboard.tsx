import { FileText, Globe, Percent, Users } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { Link } from "react-router-dom";

import { useAdminDashboard } from "@/hooks/useAdminDashboard";

function CardMetrica({
  icon: Icon, label, valor, detalhe, to,
}: {
  icon: LucideIcon; label: string; valor: number; detalhe?: string; to?: string;
}) {
  const conteudo = (
    <>
      <Icon className="mb-3 h-5 w-5 text-stone-400" strokeWidth={1.5} />
      <p className="font-mono text-2xl font-black text-stone-900">{valor}</p>
      <p className="mt-1 text-xs font-semibold tracking-wide text-stone-500 uppercase">{label}</p>
      {detalhe && <p className="mt-1 text-xs text-stone-400">{detalhe}</p>}
    </>
  );
  if (!to) return <div className="border border-stone-200 p-5">{conteudo}</div>;
  return (
    <Link to={to} className="border border-stone-200 p-5 transition-colors hover:border-stone-900">
      {conteudo}
    </Link>
  );
}

/** Visão geral do painel administrativo: números reais das áreas que já têm endpoint de listagem (conteúdo, ligas rastreadas na SportMonks, odds, perfis). */
export default function AdminDashboard() {
  const dados = useAdminDashboard();

  return (
    <div>
      <h2 className="mb-1 font-serif text-2xl font-bold text-stone-900">Visão Geral</h2>
      <p className="mb-6 text-sm text-stone-500">Painel administrativo do EntreOdds.</p>

      {dados.isLoading ? (
        <p className="py-8 text-center text-sm text-stone-400">Carregando números...</p>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <CardMetrica
            icon={FileText}
            label="Artigos"
            valor={dados.articles}
            detalhe={`${dados.articlesPublicados} publicados · ${dados.articlesRascunho} rascunhos`}
            to="/admin/conteudo"
          />
          <CardMetrica
            icon={Globe}
            label="Ligas (SportMonks)"
            valor={dados.smLeagues}
            detalhe="Rastreadas na tela de Estatísticas"
            to="/admin/sportmonks"
          />
          <CardMetrica
            icon={Percent}
            label="Oportunidades de Odds"
            valor={dados.odds}
            detalhe={`${dados.oddsAtivas} ativas agora`}
            to="/admin/odds"
          />
          <CardMetrica icon={Users} label="Usuários" valor={dados.usuarios} detalhe="Perfis cadastrados" />
        </div>
      )}
    </div>
  );
}
