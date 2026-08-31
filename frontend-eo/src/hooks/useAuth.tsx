import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createContext, type ReactNode, useContext, useMemo } from "react";

import { api, tokenStorage } from "@/lib/api";

/** Espelha `ProfileSerializer` de `apps/accounts/serializers.py`. */
export interface Profile {
  user: string;
  email: string;
  name: string;
  username: string;
  bio: string | null;
  avatar: string | null;
  banner: string | null;
  visibility: "public" | "members" | "private";
  is_bot: boolean;
}

interface AuthContextValue {
  profile: Profile | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

async function buscarPerfilAtual(): Promise<Profile | null> {
  if (!tokenStorage.getAccess()) return null;
  try {
    const { data } = await api.get<Profile>("/accounts/me/");
    return data;
  } catch {
    return null;
  }
}

/**
 * Provedor global de autenticação — envolve toda a árvore em `App.tsx`.
 * O perfil do usuário logado fica em cache do React Query (chave `["me"]`),
 * não em `useState` solto: assim, qualquer parte do app pode invalidar essa
 * query (ex.: depois de editar o perfil) e a Navbar reage automaticamente,
 * sem precisar de um Context "manual" replicando o que o React Query já
 * resolve melhor.
 */
export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();

  const { data: profile, isLoading } = useQuery({
    queryKey: ["me"],
    queryFn: buscarPerfilAtual,
    staleTime: 5 * 60 * 1000,
  });

  const value = useMemo<AuthContextValue>(
    () => ({
      profile: profile ?? null,
      isLoading,
      isAuthenticated: Boolean(profile),
      login: async (email, password) => {
        const { data } = await api.post("/auth/token/", { email, password });
        tokenStorage.set(data.access, data.refresh);
        await queryClient.invalidateQueries({ queryKey: ["me"] });
      },
      logout: () => {
        tokenStorage.clear();
        queryClient.setQueryData(["me"], null);
      },
    }),
    [profile, isLoading, queryClient],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth precisa ser usado dentro de <AuthProvider>.");
  return ctx;
}
