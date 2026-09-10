import { clsx } from "clsx";
import {
  Award,
  BarChart3,
  Database,
  FileText,
  Globe,
  LayoutDashboard,
  ListChecks,
  MapPinned,
  Percent,
  ShieldAlert,
  ShoppingBag,
  Sparkles,
  Trophy,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { Link, NavLink, Outlet } from "react-router-dom";

import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useAuth } from "@/hooks/useAuth";
import { isAdminEmail } from "@/lib/adminAccess";

interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  end?: boolean;
}

const NAV_ITEMS: NavItem[] = [
  { to: "/admin", label: "Visão Geral", icon: LayoutDashboard, end: true },
  { to: "/admin/conteudo", label: "Conteúdo Editorial", icon: FileText },
  { to: "/admin/odds", label: "Odds & Oportunidades", icon: Percent },
  { to: "/admin/catalogo", label: "Catálogo Esportivo", icon: Trophy },
  { to: "/admin/ligas-api", label: "Ligas (api-football)", icon: Globe },
  { to: "/admin/coleta", label: "Coleta de Dados", icon: Database },
  { to: "/admin/previsoes", label: "Motor de Previsão", icon: Sparkles },
  { to: "/admin/analises", label: "Central de Análises", icon: BarChart3 },
  { to: "/admin/loja", label: "Loja & Economia", icon: ShoppingBag },
  { to: "/admin/boloes", label: "Bolões", icon: ListChecks },
  { to: "/admin/ranking", label: "Ranking", icon: Award },
  { to: "/admin/liga", label: "Liga", icon: MapPinned },
];

function navLinkClasses({ isActive }: { isActive: boolean }) {
  return clsx(
    "flex items-center gap-2.5 px-3 py-2 text-xs font-semibold tracking-wide uppercase transition-colors",
    isActive ? "bg-stone-900 text-paper" : "text-stone-500 hover:bg-stone-100 hover:text-stone-900",
  );
}

/**
 * Casca do painel administrativo do site (`/admin/*`) — área de gestão
 * dentro do PRÓPRIO frontend React, separada do Django Admin (que continua
 * existindo em `/admin/` no backend, para quem tem `is_staff`). Esta aqui é
 * gated por e-mail (`isAdminEmail`, ver `lib/adminAccess.ts`), pensada para
 * uso do dia a dia sem precisar abrir o backend.
 */
export function AdminLayout() {
  const { profile, isLoading, isAuthenticated } = useAuth();

  if (isLoading) return <LoadingState label="Verificando acesso..." />;

  if (!isAuthenticated) {
    return (
      <div className="mx-auto max-w-md py-16">
        <EmptyState
          icon={ShieldAlert}
          title="Faça login para continuar"
          description="O painel administrativo exige uma conta autorizada."
        />
        <div className="mt-4 text-center">
          <Link to="/entrar" className="text-sm font-semibold text-stone-700 underline underline-offset-4 hover:text-stone-900">
            Ir para o login
          </Link>
        </div>
      </div>
    );
  }

  if (!isAdminEmail(profile?.email)) {
    return (
      <div className="mx-auto max-w-md py-16">
        <EmptyState
          icon={ShieldAlert}
          title="Acesso restrito"
          description="Esta conta não tem acesso ao painel administrativo."
        />
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 gap-8 lg:grid-cols-[13rem_1fr]">
      <aside className="lg:sticky lg:top-24 lg:self-start">
        <p className="mb-3 px-3 text-[10px] font-bold tracking-widest text-stone-400 uppercase">Painel Administrativo</p>
        <nav className="flex gap-1 overflow-x-auto lg:flex-col lg:overflow-visible">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink key={item.to} to={item.to} end={item.end} className={navLinkClasses}>
                <Icon className="h-3.5 w-3.5 shrink-0" />
                <span className="whitespace-nowrap">{item.label}</span>
              </NavLink>
            );
          })}
        </nav>
      </aside>

      <div className="min-w-0">
        <Outlet />
      </div>
    </div>
  );
}
