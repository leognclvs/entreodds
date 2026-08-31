import { SectionTitle } from "@/components/ui/SectionTitle";

/** Placeholder consistente para páginas ainda não construídas — evita link quebrado enquanto o restante do site é desenhado aos poucos. */
export function ComingSoon({ title, subtitle }: { title: string; subtitle?: string }) {
  return (
    <div className="py-8">
      <SectionTitle title={title} subtitle={subtitle} />
      <p className="text-center text-stone-400">Esta seção está em construção.</p>
    </div>
  );
}
