import { clsx } from "clsx";
import {
  Award,
  BarChart3,
  FileText,
  Globe,
  LayoutDashboard,
  ListChecks,
  MapPinned,
  ShieldAlert,
  ShoppingBag,
  Database,
  Radio,
  CalendarDays,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { Link, NavLink, Outlet } from "react-router-dom";

import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useAuth } from "@/hooks/useAuth";
import { isAdminEmail } from "@/lib/adminAccess";
import { legacyGamesEnabled, legacyPagesEnabled } from "@/config/productFeatures";

interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  end?: boolean;
}

const NAV_ITEMS: NavItem[] = [
  { to: "/admin", label: "Visão Geral", icon: LayoutDashboard, end: true },
  { to: "/admin/conteudo", label: "Conteúdo Editorial", icon: FileText },
  { to: "/admin/sofascore", label: "Ligas (Sofascore)", icon: Globe },
  { to: "/admin/catalogo", label: "Catálogo Esportivo", icon: Database },
  { to: "/admin/partidas", label: "Partidas & Estatísticas", icon: CalendarDays },
  { to: "/admin/analises", label: "Análises Estatísticas", icon: BarChart3 },
  { to: "/admin/transmissao", label: "Transmissão ao vivo", icon: Radio },
  { to: "/admin/loja", label: "Loja & Economia", icon: ShoppingBag },
  { to: "/admin/boloes", label: "Bolões", icon: ListChecks },
  { to: "/admin/ranking", label: "Ranking", icon: Award },
  { to: "/admin/liga", label: "Liga", icon: MapPinned },
];

// Ideia futura: seções admin de apostas/palpites (bolões, ranking e liga) (ver `legacyPagesEnabled`).
const FUTURE_ADMIN = ["/admin/boloes", "/admin/ranking", "/admin/liga"];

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
          {NAV_ITEMS.filter(item => (legacyGamesEnabled || item.to !== "/admin/boloes") && (legacyPagesEnabled || !FUTURE_ADMIN.includes(item.to))).map((item) => {
            const Icon = item.icon;
            return (
              <NavLink key={item.to} to={item.to} end={item.end} className={navLinkClasses}>
                <Icon className="h-3.5 w-3.5 shrink-0" />
                <span className="whitespace-nowrap">{!legacyGamesEnabled && item.to === "/admin/loja" ? "Loja & Assinaturas" : item.label}</span>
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
