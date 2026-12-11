import type { ReactNode } from "react";

import type { Choice } from "@/hooks/useStudio";

/** Controle compacto: 28 px de altura, texto de 13 px. */
export const controle =
  "h-7 w-full border border-stone-300 bg-white px-2 text-[13px] text-stone-900 outline-none transition-colors focus:border-stone-900 disabled:opacity-40";

export const botao =
  "inline-flex h-7 items-center justify-center gap-1.5 border border-stone-300 px-3 text-[13px] font-semibold transition-colors hover:border-stone-900 disabled:cursor-not-allowed disabled:opacity-40";
export const botaoPrimario = `${botao} border-stone-900 bg-stone-900 text-paper hover:bg-stone-700`;

export function Campo({ rotulo, children, className = "" }: { rotulo: string; children: ReactNode; className?: string }) {
  return (
    <label className={`block ${className}`}>
      <span className="mb-0.5 block text-[13px] text-stone-600">{rotulo}</span>
      {children}
    </label>
  );
}

export function Seletor({
  rotulo,
  value,
  onChange,
  choices,
  vazio = "Todos",
  disabled = false,
}: {
  rotulo: string;
  value: string;
  onChange: (v: string) => void;
  choices: Choice[];
  vazio?: string;
  disabled?: boolean;
}) {
  return (
    <Campo rotulo={rotulo}>
      <select aria-label={rotulo} className={controle} disabled={disabled} value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">{vazio}</option>
        {choices.map((c) => (
          <option key={c.id} value={c.id}>
            {c.name}
          </option>
        ))}
      </select>
    </Campo>
  );
}

/** Escolha exclusiva em forma de botões lado a lado. */
export function Segmentado<T extends string>({
  rotulo,
  value,
  onChange,
  opcoes,
  disabled,
}: {
  rotulo: string;
  value: T;
  onChange: (v: T) => void;
  opcoes: { id: T; nome: string }[];
  disabled?: boolean;
}) {
  return (
    <div>
      <span className="mb-0.5 block text-[13px] text-stone-600">{rotulo}</span>
      <div className="flex h-7 border border-stone-300" role="group" aria-label={rotulo}>
        {opcoes.map((o) => (
          <button
            key={o.id}
            type="button"
            disabled={disabled}
            aria-pressed={value === o.id}
            onClick={() => onChange(o.id)}
            className={`flex-1 border-r border-stone-300 px-1 text-[13px] font-semibold transition-colors last:border-r-0 disabled:opacity-40 ${
              value === o.id ? "bg-stone-900 text-paper" : "text-stone-600 hover:bg-stone-100"
            }`}
          >
            {o.nome}
          </button>
        ))}
      </div>
    </div>
  );
}

export function Aviso({ tipo, children }: { tipo: "erro" | "ok"; children: ReactNode }) {
  return (
    <p
      role={tipo === "erro" ? "alert" : "status"}
      className={`mb-3 border px-3 py-1.5 text-sm ${tipo === "erro" ? "border-red-300 bg-red-50 text-red-700" : "border-emerald-300 bg-emerald-50 text-emerald-700"}`}
    >
      {children}
    </p>
  );
}

export function Vazio({ titulo, children }: { titulo: string; children?: ReactNode }) {
  return (
    <div className="border border-dashed border-stone-300 px-4 py-8 text-center">
      <p className="text-sm font-semibold text-stone-700">{titulo}</p>
      {children && <div className="mx-auto mt-1 max-w-md text-sm text-stone-600">{children}</div>}
    </div>
  );
}

/** Bloco recolhível único por aba: metodologia, regras e avisos saem das telas e ficam aqui. */
export function ComoLer({ children, titulo = "Como ler esta tela" }: { children: ReactNode; titulo?: string }) {
  return (
    <details className="my-1.5 text-[13px] text-stone-600">
      <summary className="cursor-pointer font-semibold text-stone-900">{titulo}</summary>
      <div className="mt-1 max-w-3xl space-y-1">{children}</div>
    </details>
  );
}

/** Seção recolhível dos filtros (Recorte, Perfis, Jogos, Avançado), separada por linha em vez de moldura. */
export function Grupo({ titulo, aberto = false, children }: { titulo: string; aberto?: boolean; children: ReactNode }) {
  return (
    <details open={aberto} className="border-b border-stone-200 py-1.5">
      <summary className="cursor-pointer text-[13px] font-semibold text-stone-900">{titulo}</summary>
      <div className="mt-1.5 space-y-2">{children}</div>
    </details>
  );
}
