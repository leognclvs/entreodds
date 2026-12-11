import { Link } from "react-router-dom";

import { API_BASE_URL } from "@/lib/api";
import { legacyGamesEnabled, legacyPagesEnabled } from "@/config/productFeatures";

const SECOES = [
  { to: "/noticias", label: "Notícias" },
  { to: "/analises", label: "Análises" },
  { to: "/estatisticas", label: "Estatísticas" },
  { to: "/probabilidades", label: "Probabilidades" },
];

const COMUNIDADE = [
  { to: "/comunidade", label: legacyGamesEnabled ? "Ranking & Bolões" : "Comunidade" },
  { to: "/reputacao", label: "Como funciona a reputação" },
  { to: "/regulamento", label: "Regulamento" },
];

export function Footer() {
  return (
    <footer className="mt-16 border-t-2 border-stone-800">
      <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
        <div className={legacyPagesEnabled ? "grid gap-8 md:grid-cols-4" : "grid gap-8 md:grid-cols-3"}>
          <div>
            <p className="font-serif text-xl font-bold text-stone-900">Entre Odds</p>
            <p className="mt-2 text-sm text-stone-500">
              Editorial independente dedicado a análises profundas de futebol, estatísticas avançadas,
              probabilidades esportivas.
            </p>
          </div>

          <div>
            <p className="text-xs tracking-widest text-stone-400 uppercase">Seções</p>
            <ul className="mt-3 space-y-2">
              {SECOES.map((secao) => (
                <li key={secao.to}>
                  <Link to={secao.to} className="text-sm text-stone-600 hover:text-stone-900">
                    {secao.label}
                  </Link>
                </li>
              ))}
            </ul>
          </div>

          {legacyPagesEnabled && (
          <div>
            <p className="text-xs tracking-widest text-stone-400 uppercase">Comunidade</p>
            <ul className="mt-3 space-y-2">
              {COMUNIDADE.map((item) => (
                <li key={item.to}>
                  <Link to={item.to} className="text-sm text-stone-600 hover:text-stone-900">
                    {item.label}
                  </Link>
                </li>
              ))}
            </ul>
          </div>
          )}

          <div>
            <p className="text-xs tracking-widest text-stone-400 uppercase">Sobre</p>
            <p className="mt-3 text-sm text-stone-500">
              Conteúdo informativo sobre futebol. As probabilidades são estimativas estatísticas e
              não garantem resultados.
            </p>
            <a href={`${API_BASE_URL}/admin/`} className="mt-3 inline-block text-xs text-stone-400 hover:text-stone-600">
              Área Administrativa
            </a>
          </div>
        </div>

        <div className="mt-8 flex flex-col gap-2 border-t border-stone-200 pt-6 text-xs text-stone-400 sm:flex-row sm:items-center sm:justify-between">
          <span>© {new Date().getFullYear()} Entre Odds. Todos os direitos reservados.</span>
          <a href="https://football-logos.cc/" target="_blank" rel="noreferrer" className="hover:underline">Escudos: football-logos.cc. Marcas pertencem aos respectivos titulares.</a>
          <span>
            Pressione <kbd className="rounded border border-stone-300 px-1">Ctrl K</kbd> para buscar
          </span>
        </div>
      </div>
    </footer>
  );
}
