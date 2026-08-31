import { Plus } from "lucide-react";
import { Link } from "react-router-dom";

import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useAuth } from "@/hooks/useAuth";
import { useBoloes } from "@/hooks/useBoloes";
import type { BolaoStatus } from "@/types/boloes";

const STATUS_LABEL: Record<BolaoStatus, string> = { aguardando: "Aguardando início", ativo: "Ativo", finalizado: "Finalizado", pausado: "Pausado" };
const STATUS_CLASSES: Record<BolaoStatus, string> = {
  aguardando: "bg-blue-100 text-blue-800",
  ativo: "bg-emerald-100 text-emerald-800",
  finalizado: "bg-stone-200 text-stone-600",
  pausado: "bg-amber-100 text-amber-800",
};

export function BoloesTab() {
  const { isAuthenticated } = useAuth();
  const { data: boloes, isLoading } = useBoloes();

  return (
    <div>
      {isAuthenticated && (
        <div className="mb-4 flex justify-end">
          <Link
            to="/boloes/criar"
            className="inline-flex items-center gap-1.5 bg-stone-900 px-4 py-2 text-xs font-bold tracking-wide text-paper uppercase hover:bg-stone-700"
          >
            <Plus className="h-3.5 w-3.5" /> Criar bolão
          </Link>
        </div>
      )}

      {isLoading ? (
        <LoadingState />
      ) : !boloes || boloes.length === 0 ? (
        <EmptyState title="Nenhum bolão disponível no momento" />
      ) : (
        <BoloesGrid boloes={boloes} />
      )}
    </div>
  );
}

function BoloesGrid({ boloes }: { boloes: NonNullable<ReturnType<typeof useBoloes>["data"]> }) {
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
      {boloes.map((b) => (
        <Link key={b.id} to={`/bolao/${b.id}`} className="block border border-stone-200 transition-colors hover:border-stone-900">
          {b.image && <div className="aspect-16/9 overflow-hidden bg-stone-100"><img src={b.image} alt="" className="h-full w-full object-cover" /></div>}
          <div className="p-4">
            <div className="mb-2 flex items-center justify-between">
              <span className="text-[10px] font-semibold tracking-widest text-stone-400 uppercase">{b.competition || "Bolão"}</span>
              <span className={`px-1.5 py-0.5 text-[10px] font-bold uppercase ${STATUS_CLASSES[b.status]}`}>{STATUS_LABEL[b.status]}</span>
            </div>
            <h3 className="font-serif text-lg font-bold text-stone-900">{b.name}</h3>
            {b.description && <p className="mt-1 line-clamp-2 text-sm text-stone-500">{b.description}</p>}
            <p className="mt-3 text-xs text-stone-400">
              {new Date(b.start_date).toLocaleDateString("pt-BR")} — {new Date(b.end_date).toLocaleDateString("pt-BR")}
            </p>
          </div>
        </Link>
      ))}
    </div>
  );
}
