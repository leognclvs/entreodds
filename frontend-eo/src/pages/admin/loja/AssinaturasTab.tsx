import { useState } from "react";

import { UserPicker } from "@/components/admin/UserPicker";
import { useGrantPremium } from "@/hooks/useBilling";
import { classeInput, classeLabel } from "@/pages/admin/adminFormStyles";

const ATALHOS_DIAS = [7, 30, 90, 365];

/** Aba "Assinaturas" — concessão manual de Premium por N dias (`AdminGrantPremiumView`, novo). Não substitui o Stripe (assinatura recorrente de verdade continua lá) — é o fallback pra cortesia, teste ou suporte, mesmo espírito de "Ajustar Tackle manualmente" na aba Economia. */
export function AssinaturasTab() {
  const conceder = useGrantPremium();

  const [userId, setUserId] = useState<string | null>(null);
  const [userLabel, setUserLabel] = useState<string | null>(null);
  const [dias, setDias] = useState(30);
  const [mensagem, setMensagem] = useState<string | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  async function handleConceder(event: React.FormEvent) {
    event.preventDefault();
    setErro(null);
    setMensagem(null);
    if (!userId) {
      setErro("Selecione um usuário.");
      return;
    }
    try {
      const sub = await conceder.mutateAsync({ user_id: userId, days: dias });
      const expira = new Date(sub.expires_at ?? "").toLocaleDateString("pt-BR", { day: "2-digit", month: "long", year: "numeric" });
      setMensagem(`Premium concedido a ${userLabel} — válido até ${expira}.`);
      setUserId(null);
      setUserLabel(null);
    } catch {
      setErro("Não foi possível conceder o Premium.");
    }
  }

  return (
    <div className="max-w-2xl">
      <div className="border border-stone-200 bg-white p-5">
        <h3 className="mb-1 font-serif text-base font-bold text-stone-900">Conceder Premium manualmente</h3>
        <p className="mb-4 text-xs text-stone-500">
          Para cortesias, testes ou suporte — não depende do Stripe. Se o usuário já for Premium, os dias somam ao prazo atual em vez de resetar.
        </p>

        <form onSubmit={handleConceder} className="space-y-4">
          <UserPicker selectedUserId={userId} selectedLabel={userLabel} onSelect={(id, label) => { setUserId(id); setUserLabel(label); }} />

          <div>
            <label className={classeLabel}>Duração (dias)</label>
            <div className="flex flex-wrap items-center gap-2">
              <input
                type="number"
                min={1}
                max={3650}
                className={`${classeInput} max-w-32`}
                value={dias}
                onChange={(e) => setDias(Number(e.target.value))}
              />
              {ATALHOS_DIAS.map((d) => (
                <button
                  key={d}
                  type="button"
                  onClick={() => setDias(d)}
                  className={`border px-2.5 py-1.5 text-xs font-semibold ${
                    dias === d ? "border-stone-900 bg-stone-900 text-paper" : "border-stone-300 text-stone-600 hover:border-stone-500"
                  }`}
                >
                  {d === 365 ? "1 ano" : `${d} dias`}
                </button>
              ))}
            </div>
          </div>

          {erro && <p className="border border-red-300 bg-red-50 p-2 text-xs text-red-700">{erro}</p>}
          {mensagem && <p className="border border-emerald-300 bg-emerald-50 p-2 text-xs text-emerald-700">{mensagem}</p>}

          <button
            type="submit"
            disabled={conceder.isPending}
            className="bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700 disabled:opacity-50"
          >
            {conceder.isPending ? "Concedendo..." : "Conceder Premium"}
          </button>
        </form>
      </div>
    </div>
  );
}
