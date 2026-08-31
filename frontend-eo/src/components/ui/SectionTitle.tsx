/**
 * Título de seção "estilo jornal": uma linha horizontal fina de cada lado
 * do texto, deixando o título visualmente centralizado como o cabeçalho de
 * um capítulo. Reaproveitado em toda página que lista conteúdo (Notícias,
 * Análises, e cada seção da Home).
 */
export function SectionTitle({ title, subtitle }: { title: string; subtitle?: string }) {
  return (
    <div className="mb-8">
      <div className="mb-2 flex items-center gap-4">
        <div className="h-px flex-1 bg-stone-300" />
        <h2 className="whitespace-nowrap font-serif text-2xl font-bold sm:text-3xl">{title}</h2>
        <div className="h-px flex-1 bg-stone-300" />
      </div>
      {subtitle && <p className="text-center text-sm tracking-wide text-stone-500">{subtitle}</p>}
    </div>
  );
}
