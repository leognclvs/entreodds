import { Outlet } from "react-router-dom";

import { Footer } from "@/components/layout/Footer";
import { Header } from "@/components/layout/Header";
import { Navbar } from "@/components/layout/Navbar";

/** Casca comum a toda página pública: Header (manchete+relógio), Navbar, conteúdo da rota atual (`<Outlet/>`), Footer. */
export function MainLayout() {
  return (
    <div className="min-h-screen bg-paper font-sans text-stone-900">
      <Header />
      <Navbar />
      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        <Outlet />
      </main>
      <Footer />
    </div>
  );
}
