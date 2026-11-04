import type { ReactNode } from "react";

import type { Choice } from "@/hooks/useStudio";

export const controle =
  "w-full border border-stone-300 bg-transparent px-3 py-2 text-sm text-stone-900 outline-none transition-colors focus:border-stone-900 disabled:opacity-40";

export const botao =
  "inline-flex items-center justify-center gap-2 border border-stone-300 px-4 py-2 text-xs font-semibold tracking-wider uppercase transition-colors hover:border-stone-900 disabled:cursor-not-allowed disabled:opacity-40";
export const botaoPrimario = `${botao} border-stone-900 bg-stone-900 text-paper hover:bg-stone-700`;

export function Campo({ rotulo, children, className = "" }: { rotulo: string; children: ReactNode; className?: string }) {
  return (
    <label className={`block ${className}`}>
      <span className="mb-1 block text-[10px] font-semibold tracking-wider text-stone-500 uppercase">{rotulo}</span>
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
      <span className="mb-1 block text-[10px] font-semibold tracking-wider text-stone-500 uppercase">{rotulo}</span>
      <div className="flex border border-stone-300" role="group" aria-label={rotulo}>
        {opcoes.map((o) => (
          <button
            key={o.id}
            type="button"
            disabled={disabled}
            aria-pressed={value === o.id}
            onClick={() => onChange(o.id)}
            className={`flex-1 px-2 py-2 text-xs font-semibold transition-colors disabled:opacity-40 ${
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
      className={`mb-4 border px-3 py-2 text-sm ${tipo === "erro" ? "border-red-300 bg-red-50 text-red-700" : "border-emerald-300 bg-emerald-50 text-emerald-700"}`}
    >
      {children}
    </p>
  );
}

export function Vazio({ titulo, children }: { titulo: string; children?: ReactNode }) {
  return (
    <div className="border border-dashed border-stone-300 px-6 py-12 text-center">
      <p className="font-serif text-lg font-semibold text-stone-700">{titulo}</p>
      {children && <div className="mx-auto mt-1 max-w-md text-sm text-stone-500">{children}</div>}
    </div>
  );
}
