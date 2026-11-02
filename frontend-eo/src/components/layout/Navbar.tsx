import { clsx } from "clsx";
import { ChevronDown, Crown, LayoutDashboard, LogOut, Menu, Moon, Rss, Search, Sun, Settings, ShoppingBag, Sliders, User, Users, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";

import { SearchModal } from "@/components/layout/SearchModal";
import { useAuth } from "@/hooks/useAuth";
import { useTheme } from "@/hooks/useTheme";
import { isAdminEmail } from "@/lib/adminAccess";
import { NAV_LINKS } from "@/lib/navigation";

function navLinkClasses({ isActive }: { isActive: boolean }) {
  return clsx(
    "px-5 py-2 text-sm font-semibold tracking-widest uppercase underline-offset-8",
    isActive ? "text-stone-900 underline decoration-2" : "text-stone-500 hover:text-stone-900",
  );
}

/**
 * Barra de navegação, separada do Header (que só tem a manchete/relógio).
 * Em telas `md+`, um grid de 3 colunas (`1fr auto 1fr`) centraliza os
 * links de verdade mesmo com a coluna da direita (busca/conta) tendo
 * largura variável — sem o grid, os links "puxariam" para a esquerda toda
 * vez que o menu de usuário logado (mais largo que os botões de login)
 * estivesse presente.
 */
export function Navbar() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const [userMenuOpen, setUserMenuOpen] = useState(false);
  const userMenuRef = useRef<HTMLDivElement>(null);
  const { isAuthenticated, profile, logout } = useAuth();
  const { tema, alternar: alternarTema } = useTheme();
  const location = useLocation();
  const navigate = useNavigate();
  const podeAcessarAdmin = isAdminEmail(profile?.email);

  // As 4 seções ficam sempre visíveis (a ativa ganha sublinhado, via
  // `navLinkClasses` acima) — o nome dela também aparece gigante no Header
  // (ver `components/layout/Header.tsx`), mas a lista aqui não muda de
  // conteúdo entre páginas, o que é o que mantém a largura da coluna
  // central do grid CONSTANTE e, por tabela, a posição do link "Home"
  // estável (ver comentário no grid abaixo). "Home" só faz sentido fora da
  // própria Home (lá, clicar no título "Entre Odds" já cumpre esse papel).
  const showHomeLink = location.pathname !== "/";

  useEffect(() => {
    setMobileOpen(false);
    setUserMenuOpen(false);
  }, [location.pathname]);

  // Fecha o menu de usuário ao clicar fora (substitui um `onBlur` com
  // setTimeout que às vezes fechava o menu ANTES do clique no link registrar).
  useEffect(() => {
    if (!userMenuOpen) return;
    function onPointerDown(e: PointerEvent) {
      if (userMenuRef.current && !userMenuRef.current.contains(e.target as Node)) {
        setUserMenuOpen(false);
      }
    }
    document.addEventListener("pointerdown", onPointerDown);
    return () => document.removeEventListener("pointerdown", onPointerDown);
  }, [userMenuOpen]);

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setSearchOpen(true);
      }
    }
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, []);

  return (
    <nav className="border-b border-stone-300 bg-paper">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        {/* Desktop */}
        {/*
          Grid de 3 colunas: as duas laterais são `1fr` (dividem igualmente
          o espaço sobrando) e a do meio é `auto` (do tamanho exato do seu
          conteúdo) — o truque clássico pra manter o conteúdo do MEIO
          sempre no centro ótico da barra, não importa o que exista nas
          laterais. "Home" fica alinhado à ESQUERDA da coluna 1 (não perto
          do centro) de propósito — bem longe do grupo de seções, do outro
          lado do respiro que o grid cria sozinho — e a coluna do meio
          agora SEMPRE lista as 4 seções (nunca varia de conteúdo entre
          páginas), então a largura das colunas nunca muda ao navegar: a
          posição de "Home" fica estável.
        */}
        <div className="hidden md:grid md:grid-cols-[1fr_auto_1fr] md:items-center">
          <div className="flex items-center">
            {showHomeLink && (
              <Link to="/" className="text-sm font-semibold tracking-widest text-stone-500 uppercase hover:text-stone-900">
                Home
              </Link>
            )}
          </div>
          <div className="flex items-center justify-center">
            {NAV_LINKS.map((link) => (
              <NavLink key={link.to} to={link.to} className={navLinkClasses}>
                {link.label}
              </NavLink>
            ))}
          </div>
          <div className="flex items-center justify-end gap-3 py-3">
            <button
              onClick={() => setSearchOpen(true)}
              className="flex items-center gap-2 text-sm text-stone-500 hover:text-stone-900"
            >
              <Search className="h-4 w-4" />
              Buscar
              <kbd className="rounded border border-stone-300 px-1.5 py-0.5 text-[10px] text-stone-400">Ctrl K</kbd>
            </button>

            <button
              onClick={alternarTema}
              aria-label={tema === "dark" ? "Ativar tema claro" : "Ativar tema escuro"}
              title={tema === "dark" ? "Tema claro" : "Tema escuro"}
              className="text-stone-500 hover:text-stone-900"
            >
              {tema === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>

            {!isAuthenticated ? (
              <div className="flex items-center gap-2">
                <Link to="/entrar" className="border border-stone-300 px-4 py-1.5 text-xs font-semibold tracking-wider uppercase text-stone-700 hover:border-stone-900">
                  Entrar
                </Link>
                <Link to="/cadastro" className="bg-stone-900 px-4 py-1.5 text-xs font-semibold tracking-wider text-paper uppercase hover:bg-stone-800">
                  Criar conta
                </Link>
              </div>
            ) : (
              <div className="relative" ref={userMenuRef}>
                <button
                  onClick={() => setUserMenuOpen((v) => !v)}
                  className="flex items-center gap-2 text-sm text-stone-700"
                >
                  <span className="flex h-7 w-7 items-center justify-center rounded-full bg-stone-800 text-xs font-bold text-paper">
                    {profile?.username?.charAt(0).toUpperCase()}
                  </span>
                  <span className="max-w-[8rem] truncate">{profile?.username}</span>
                  <ChevronDown className="h-3.5 w-3.5 text-stone-400" />
                </button>
                {userMenuOpen && (
                  <div className="absolute right-0 z-40 mt-2 w-52 border border-stone-200 bg-paper py-1 shadow-xl">
                    <Link to={`/perfil/${profile?.username}`} className="flex items-center gap-2 px-4 py-2 text-sm text-stone-700 hover:bg-stone-100">
                      <User className="h-4 w-4" /> Meu perfil
                    </Link>
                    <Link to="/feed" className="flex items-center gap-2 px-4 py-2 text-sm text-stone-700 hover:bg-stone-100">
                      <Rss className="h-4 w-4" /> Feed
                    </Link>
                    <Link to="/comunidade" className="flex items-center gap-2 px-4 py-2 text-sm text-stone-700 hover:bg-stone-100">
                      <Users className="h-4 w-4" /> Comunidade
                    </Link>
                    <Link to="/ferramentas" className="flex items-center gap-2 px-4 py-2 text-sm text-stone-700 hover:bg-stone-100">
                      <Sliders className="h-4 w-4" /> Minhas Ferramentas
                    </Link>
                    <Link to="/premium" className="flex items-center gap-2 px-4 py-2 text-sm text-amber-700 hover:bg-stone-100">
                      <Crown className="h-4 w-4" /> Assinatura Premium
                    </Link>
                    <Link to="/loja" className="flex items-center gap-2 px-4 py-2 text-sm text-stone-700 hover:bg-stone-100">
                      <ShoppingBag className="h-4 w-4" /> Loja
                    </Link>
                    <Link
                      to="/configuracoes"
                      className="flex items-center gap-2 border-t border-stone-100 px-4 py-2 text-sm text-stone-700 hover:bg-stone-100"
                    >
                      <Settings className="h-4 w-4" /> Configurações
                    </Link>
                    {podeAcessarAdmin && (
                      <Link
                        to="/admin"
                        className="flex items-center gap-2 border-t border-stone-100 px-4 py-2 text-sm text-stone-700 hover:bg-stone-100"
                      >
                        <LayoutDashboard className="h-4 w-4" /> Painel Administrativo
                      </Link>
                    )}
                    <button
                      onClick={() => {
                        logout();
                        navigate("/");
                      }}
                      className="flex w-full items-center gap-2 border-t border-stone-100 px-4 py-2 text-left text-sm text-stone-700 hover:bg-stone-100"
                    >
                      <LogOut className="h-4 w-4" /> Sair
                    </button>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>

        {/* Mobile */}
        <div className="flex items-center justify-between py-3 md:hidden">
          <span className="text-sm font-semibold tracking-widest text-stone-700 uppercase">Menu</span>
          <div className="flex items-center gap-4">
            <button onClick={() => setSearchOpen(true)} className="text-stone-500">
              <Search className="h-5 w-5" />
            </button>
            <button onClick={alternarTema} aria-label="Alternar tema" className="text-stone-500">
              {tema === "dark" ? <Sun className="h-5 w-5" /> : <Moon className="h-5 w-5" />}
            </button>
            <button onClick={() => setMobileOpen((v) => !v)} className="text-stone-700">
              {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
          </div>
        </div>

        {mobileOpen && (
          <div className="border-t border-stone-200 py-2 md:hidden">
            {showHomeLink && (
              <Link to="/" className="mb-2 block border-b border-stone-200 px-2 pb-3 text-sm font-semibold text-stone-600">
                Home
              </Link>
            )}
            {NAV_LINKS.map((link) => (
              <NavLink
                key={link.to}
                to={link.to}
                className={({ isActive }) =>
                  clsx(
                    "block px-2 py-2 text-sm font-semibold",
                    isActive ? "text-stone-900 underline underline-offset-4" : "text-stone-600",
                  )
                }
              >
                {link.label}
              </NavLink>
            ))}
            {isAuthenticated && (
              <div className="mt-2 space-y-2 border-t border-stone-200 pt-2">
                <Link to="/feed" className="flex items-center gap-2 px-2 py-1 text-sm font-semibold text-stone-600">
                  <Rss className="h-4 w-4" /> Feed
                </Link>
                <Link to="/comunidade" className="flex items-center gap-2 px-2 py-1 text-sm font-semibold text-stone-600">
                  <Users className="h-4 w-4" /> Comunidade
                </Link>
                <Link to="/ferramentas" className="flex items-center gap-2 px-2 py-1 text-sm font-semibold text-stone-600">
                  <Sliders className="h-4 w-4" /> Minhas Ferramentas
                </Link>
                <Link to="/premium" className="flex items-center gap-2 px-2 py-1 text-sm font-semibold text-amber-700">
                  <Crown className="h-4 w-4" /> Assinatura Premium
                </Link>
                <Link to="/loja" className="flex items-center gap-2 px-2 py-1 text-sm font-semibold text-stone-600">
                  <ShoppingBag className="h-4 w-4" /> Loja
                </Link>
              </div>
            )}
            {podeAcessarAdmin && (
              <Link
                to="/admin"
                className="mt-2 flex items-center gap-2 border-t border-stone-200 px-2 pt-2 text-sm font-semibold text-stone-600"
              >
                <LayoutDashboard className="h-4 w-4" /> Painel Administrativo
              </Link>
            )}
            <div className="mt-2 flex gap-2 border-t border-stone-200 pt-2">
              {!isAuthenticated ? (
                <>
                  <Link to="/entrar" className="flex-1 border border-stone-300 py-2 text-center text-xs font-semibold uppercase">
                    Entrar
                  </Link>
                  <Link to="/cadastro" className="flex-1 bg-stone-900 py-2 text-center text-xs font-semibold text-paper uppercase">
                    Criar conta
                  </Link>
                </>
              ) : (
                <button onClick={logout} className="flex-1 border border-stone-300 py-2 text-center text-xs font-semibold uppercase">
                  Sair
                </button>
              )}
            </div>
          </div>
        )}
      </div>

      <SearchModal open={searchOpen} onClose={() => setSearchOpen(false)} />
    </nav>
  );
}
