import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";

import App from "@/App";
import { AuthProvider } from "@/hooks/useAuth";
import "@/index.css";

// `staleTime` de 1 minuto: evita que o React Query refaça a MESMA consulta
// (ex.: a lista de artigos publicados) toda vez que o usuário troca de aba
// e volta — dados "de leitura pública" como esses não mudam segundo a
// segundo, então cachear por um tempo curto já economiza bastante rede sem
// deixar a informação visivelmente desatualizada.
const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 60_000,
      retry: 1,
    },
  },
});

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AuthProvider>
          <App />
        </AuthProvider>
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
