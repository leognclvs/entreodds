import { classeLabel } from "@/pages/admin/adminFormStyles";

/**
 * Campo "ou cole uma URL de imagem" — alternativa ao `<input type="file">`
 * de logo/foto em Competições/Times/Jogadores. O download em si acontece
 * no BACKEND (`{logo,photo}-from-url`, ver `apps.core.image_urls`), não
 * aqui — este componente só coleta o texto da URL, que viaja junto do
 * resto do formulário (`image_url` em `*FormInput`, ver
 * `hooks/useAdminCatalog.ts`).
 */
export function ImageUrlField({ value, onChange, currentImage }: { value: string; onChange: (v: string) => void; currentImage?: string | null }) {
  return (
    <div className="mt-2">
      <label className={classeLabel}>Ou cole uma URL de imagem</label>
      <input
        type="url"
        className="w-full border border-stone-300 bg-paper px-3 py-1.5 text-xs text-stone-900 focus:border-stone-900 focus:outline-none"
        placeholder="https://..."
        value={value}
        onChange={(e) => onChange(e.target.value)}
      />
      {value.trim() && currentImage !== undefined && (
        <p className="mt-1 text-[11px] text-stone-400">Substitui a imagem atual ao salvar.</p>
      )}
    </div>
  );
}
