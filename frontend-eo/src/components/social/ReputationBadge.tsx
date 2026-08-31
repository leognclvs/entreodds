import { Shield } from "lucide-react";
import { Link } from "react-router-dom";

import type { ReputationCategory } from "@/types/social";

const CATEGORY_LABEL: Record<ReputationCategory, string> = {
  bronze: "Bronze",
  prata: "Prata",
  ouro: "Ouro",
  platina: "Platina",
  diamante: "Diamante",
  mestre: "Mestre",
  elite: "Elite",
  lendario: "Lendário",
};

/** Cores em ordem crescente de prestígio — tons neutros/terrosos para as faixas baixas, mais saturados nas altas (mesmo espírito de medalhas). */
const CATEGORY_CLASSES: Record<ReputationCategory, string> = {
  bronze: "bg-orange-50 text-orange-700 border-orange-200",
  prata: "bg-stone-100 text-stone-600 border-stone-300",
  ouro: "bg-amber-50 text-amber-700 border-amber-300",
  platina: "bg-cyan-50 text-cyan-700 border-cyan-200",
  diamante: "bg-blue-50 text-blue-700 border-blue-200",
  mestre: "bg-purple-50 text-purple-700 border-purple-200",
  elite: "bg-rose-50 text-rose-700 border-rose-200",
  lendario: "bg-gradient-to-r from-amber-50 to-rose-50 text-amber-800 border-amber-300",
};

/** Selo de faixa de reputação (0-100) — usado no cabeçalho do perfil público e em listas de ranking. */
export function ReputationBadge({
  category,
  reputation,
  linkToExplainer = false,
}: {
  category: ReputationCategory;
  reputation: string | number;
  linkToExplainer?: boolean;
}) {
  const conteudo = (
    <span
      className={`inline-flex items-center gap-1 border px-2 py-0.5 text-[10px] font-bold tracking-wide uppercase ${CATEGORY_CLASSES[category]}`}
    >
      <Shield className="h-3 w-3" /> {CATEGORY_LABEL[category]} · {Number(reputation).toFixed(0)}
    </span>
  );
  if (!linkToExplainer) return conteudo;
  return (
    <Link to="/reputacao" title="Como funciona a reputação">
      {conteudo}
    </Link>
  );
}
