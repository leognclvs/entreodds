import { Award, ShieldCheck, TrendingUp, Users, Zap } from "lucide-react";

import { SectionTitle } from "@/components/ui/SectionTitle";
import { legacyGamesEnabled } from "@/config/productFeatures";
import { REPUTATION_TIERS } from "@/config/reputationConfig";

export default function Reputacao() {
  if (!legacyGamesEnabled) return <div className="mx-auto max-w-3xl space-y-5">
    <SectionTitle title="Reputação e XP" subtitle="Reconhecimento na comunidade" />
    <p className="text-sm leading-relaxed text-stone-600">Perfis podem exibir reputação, níveis e conquistas registrados na comunidade. Esses indicadores são honoríficos e não representam saldo, rendimento ou prêmio resgatável.</p>
    <p className="text-sm leading-relaxed text-stone-600">As estatísticas de futebol e as probabilidades das partidas ficam disponíveis nas respectivas páginas esportivas.</p>
  </div>;
  return (
    <div className="mx-auto max-w-3xl">
      <SectionTitle title="Reputação e XP" subtitle="Como funciona o sistema de reputação, níveis e categorias do EntreOdds" />

      <div className="mb-8 grid grid-cols-1 gap-4 sm:grid-cols-2">
        <div className="border border-stone-200 bg-paper p-5">
          <div className="mb-2 flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-stone-700" />
            <h2 className="font-serif text-base font-bold text-stone-900">Reputação mede qualidade</h2>
          </div>
          <p className="text-sm leading-relaxed text-stone-600">
            Uma nota de 0 a 100 que reflete o quão bons são os seus palpites públicos — não quantos você fez, e sim
            quão acertados e consistentes eles são.
          </p>
        </div>
        <div className="border border-stone-200 bg-paper p-5">
          <div className="mb-2 flex items-center gap-2">
            <Zap className="h-4 w-4 text-amber-500" />
            <h2 className="font-serif text-base font-bold text-stone-900">XP mede atividade</h2>
          </div>
          <p className="text-sm leading-relaxed text-stone-600">
            Pontos ganhos por participar do site (login, palpites, bolões, perfil completo). XP nunca influencia sua
            reputação nem dá vantagem competitiva — é só progresso e cosmético.
          </p>
        </div>
      </div>

      <div className="mb-8 border border-stone-200 bg-paper p-5">
        <div className="mb-3 flex items-center gap-2">
          <TrendingUp className="h-4 w-4 text-stone-700" />
          <h2 className="font-serif text-base font-bold text-stone-900">O que compõe a reputação</h2>
        </div>
        <ul className="space-y-2 text-sm text-stone-600">
          <li>• <strong className="text-stone-800">ROI</strong> — retorno sobre o que você "investiu" em unidades nos seus palpites.</li>
          <li>• <strong className="text-stone-800">Dificuldade dos palpites</strong> — acertar resultados menos prováveis pesa mais que só ir em favoritos óbvios.</li>
          <li>• <strong className="text-stone-800">Consistência</strong> — menor variação entre os resultados pontua mais que um pico isolado de sorte.</li>
          <li>• <strong className="text-stone-800">Tempo de plataforma</strong> — conta histórica mais antiga soma um pouco.</li>
          <li>• <strong className="text-stone-800">Desempenho recente</strong> — os últimos 30 dias têm peso extra, pra reputação refletir sua fase atual.</li>
        </ul>
        <p className="mt-4 border-t border-stone-100 pt-4 text-xs text-stone-400">
          Para evitar que poucos palpites de sorte coloquem alguém no topo, a reputação só atinge seu valor cheio a
          partir de 20 previsões resolvidas — com menos que isso, ela fica proporcionalmente reduzida.
        </p>
      </div>

      <div className="mb-8 border border-stone-200 bg-paper p-5">
        <div className="mb-4 flex items-center gap-2">
          <Award className="h-4 w-4 text-stone-700" />
          <h2 className="font-serif text-base font-bold text-stone-900">Categorias</h2>
        </div>
        <div className="space-y-2">
          {[...REPUTATION_TIERS].reverse().map((tier) => (
            <div key={tier.key} className="flex items-center gap-3">
              <span className={`inline-flex w-28 items-center justify-center gap-1 border px-2.5 py-1 text-xs font-bold tracking-wide uppercase ${tier.badgeClass}`}>
                {tier.label}
              </span>
              <span className="font-mono text-xs text-stone-400">a partir de {tier.minScore}/100</span>
            </div>
          ))}
        </div>
      </div>

      <div className="border border-stone-200 bg-paper p-5">
        <div className="mb-2 flex items-center gap-2">
          <Users className="h-4 w-4 text-stone-700" />
          <h2 className="font-serif text-base font-bold text-stone-900">Como os palpites são avaliados</h2>
        </div>
        <p className="text-sm leading-relaxed text-stone-600">
          Nenhum resultado é autodeclarado. Quando você registra um palpite público numa partida, ele fica pendente
          até a partida terminar — nesse momento, o próprio sistema compara o resultado real com o seu palpite e
          decide sozinho se foi acerto, erro ou anulação. Isso garante que a reputação de todo mundo reflete
          desempenho real.
        </p>
      </div>
    </div>
  );
}
