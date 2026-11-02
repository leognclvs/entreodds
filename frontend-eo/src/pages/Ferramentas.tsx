import { SavedArticlesTab } from "@/pages/ferramentas/SavedArticlesTab";

/** "Minhas Ferramentas" — hoje reúne apenas os Artigos Salvos. */
export default function Ferramentas() {
  return (
    <div className="mx-auto max-w-3xl">
      <div className="mb-6">
        <h2 className="font-serif text-2xl font-bold text-stone-900">Minhas Ferramentas</h2>
        <p className="text-sm text-stone-500">Seus artigos salvos.</p>
      </div>
      <SavedArticlesTab />
    </div>
  );
}
