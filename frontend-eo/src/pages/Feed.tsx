import { Rss, TrendingUp } from "lucide-react";

import { UserSuggestions } from "@/components/social/UserSuggestions";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingState } from "@/components/ui/LoadingState";
import { useMyFeed } from "@/hooks/useSocial";
import type { ActivityEvent } from "@/types/social";

/** Descreve um evento de atividade em texto — hoje o backend só emite `"level_up"` (ver `apps.social.services`); qualquer outro tipo cai no fallback genérico, para o Feed não quebrar quando novos tipos forem adicionados. */
function descreverEvento(evento: ActivityEvent): string {
  if (evento.type === "level_up") {
    const nivel = evento.data.level;
    return `Subiu para o nível ${nivel}!`;
  }
  return evento.type.replace(/_/g, " ");
}

export default function Feed() {
  const { data: eventos, isLoading } = useMyFeed();

  return (
    <div className="mx-auto grid max-w-4xl gap-8 lg:grid-cols-[1fr_16rem]">
      <div>
        <div className="mb-6 flex items-center gap-2">
          <Rss className="h-5 w-5 text-stone-400" />
          <h2 className="font-serif text-2xl font-bold text-stone-900">Feed</h2>
        </div>

        {isLoading ? (
          <LoadingState />
        ) : !eventos || eventos.length === 0 ? (
          <EmptyState
            title="Nada por aqui ainda"
            description="Seu feed mostra conquistas e marcos da sua conta conforme você usa o site (ex.: subir de nível)."
          />
        ) : (
          <div className="divide-y divide-stone-100">
            {eventos.map((ev) => (
              <div key={ev.id} className="flex items-start gap-3 py-3">
                <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center bg-stone-100 text-stone-500">
                  <TrendingUp className="h-4 w-4" />
                </span>
                <div>
                  <p className="text-sm font-semibold text-stone-900">{descreverEvento(ev)}</p>
                  <p className="text-xs text-stone-400">{new Date(ev.created_at).toLocaleString("pt-BR")}</p>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <div>
        <UserSuggestions />
      </div>
    </div>
  );
}
