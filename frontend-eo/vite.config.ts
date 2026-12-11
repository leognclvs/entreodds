import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import path from "path";
import { defineConfig } from "vite";

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    // Permite importar com "@/algo" em vez de "../../algo" — caminhos
    // relativos ficam ilegíveis rápido num projeto com pastas profundas
    // (ex.: components/articles/ArticleCard.tsx importando algo de lib/).
    // `import.meta.dirname` (não `__dirname`, que não existe em módulos
    // ESM nativos) é o caminho absoluto da pasta deste arquivo.
    alias: {
      "@": path.resolve(import.meta.dirname, "./src"),
    },
  },
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
    },
  },
});
