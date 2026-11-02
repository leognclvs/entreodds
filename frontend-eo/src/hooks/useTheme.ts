import { useCallback, useEffect, useState } from "react";

export type Tema = "light" | "dark";

const STORAGE_KEY = "entreodds_theme";

function temaInicial(): Tema {
  return document.documentElement.classList.contains("dark") ? "dark" : "light";
}

/** Tema claro/escuro — a classe `dark` no <html> inverte a paleta (ver `index.css`). A escolha fica no localStorage; sem escolha, vale o tema do sistema (decidido em `index.html`, antes do primeiro render). */
export function useTheme() {
  const [tema, setTema] = useState<Tema>(temaInicial);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", tema === "dark");
  }, [tema]);

  const alternar = useCallback(() => {
    setTema((atual) => {
      const novo: Tema = atual === "dark" ? "light" : "dark";
      try {
        localStorage.setItem(STORAGE_KEY, novo);
      } catch {
        /* navegação privada: o tema só vale nesta sessão */
      }
      return novo;
    });
  }, []);

  return { tema, alternar };
}
