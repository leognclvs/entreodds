import { ArrowRight, Coins, MapPin, Shield, ShieldCheck, Trophy } from "lucide-react";
import { Link } from "react-router-dom";
import { legacyGamesEnabled } from "@/config/productFeatures";

import { SectionTitle } from "@/components/ui/SectionTitle";

export default function Regulamento() {
  if (!legacyGamesEnabled) return <div className="mx-auto max-w-3xl space-y-5">
    <SectionTitle title="Sobre a comunidade" subtitle="Futebol, estatísticas e participação" />
    <p className="text-sm leading-relaxed text-stone-600">O EntreOdds reúne conteúdo editorial, dados de futebol e análises estatísticas. As probabilidades são estimativas e não garantem resultados.</p>
    <p className="text-sm leading-relaxed text-stone-600">Perfis, comentários, seguidores e reconhecimento na comunidade são recursos de participação. Não oferecem resgate financeiro nem prêmios por resultados de jogos.</p>
    <h2 className="font-serif text-xl">Liga gratuita</h2>
    <p className="text-sm leading-relaxed text-stone-600">Quando disponível, a Liga usa rodadas com os mesmos jogos para todos. Um acerto de resultado vale 3 pontos; o placar exato vale 5 no total. Os palpites ficam ocultos até o início de cada partida e fecham no prazo original, mesmo em caso de adiamento. Só resultados finais confirmados pontuam. Cancelamentos não pontuam, e correções de resultado podem alterar a classificação.</p>
    <p className="text-sm leading-relaxed text-stone-600">Os ciclos são mensais, com títulos honoríficos e divisões. Os desempates usam pontos, placares exatos e acertos de resultado. Empates compartilham a posição e o título correspondente; se a faixa empatada atravessar um limite de acesso ou rebaixamento, os participantes empatados mantêm a divisão. Não há sorteio, fichas, resgate ou prêmio econômico.</p>
    <h2 className="font-serif text-xl">Premium</h2>
    <p className="text-sm leading-relaxed text-stone-600">A assinatura libera ferramentas de análise esportiva, relatórios e conteúdo editorial. Não concede pontos, acesso exclusivo a rodadas ou vantagens nas regras da Liga. As condições de cobrança e cancelamento são apresentadas na assinatura.</p>
    <Link to="/estatisticas" className="text-sm font-semibold underline">Explorar campeonatos</Link>
  </div>;
  return (
    <div className="mx-auto max-w-3xl">
      <SectionTitle title="Regulamento" subtitle="Como funcionam os bolões e a Liga EntreOdds" />

      <section className="mb-6 border border-stone-200 bg-paper p-5">
        <div className="mb-3 flex items-center gap-2">
          <Coins className="h-4 w-4 text-amber-600" />
          <h2 className="font-serif text-lg font-bold text-stone-900">Bolões</h2>
        </div>
        <div className="space-y-3 text-sm leading-relaxed text-stone-600">
          <p>
            Cada bolão tem sua própria competição de palpites, com um conjunto de partidas definido pelo admin. Ao
            entrar num bolão (automático no primeiro palpite), você recebe uma quantidade inicial de{" "}
            <strong className="text-stone-800">fichas</strong> — moeda virtual válida só dentro daquele bolão, sem
            custo nem valor real.
          </p>
          <p>
            <strong className="text-stone-800">Como apostar:</strong> em cada partida do bolão, escolha mandante,
            empate ou visitante e informe quantas fichas quer arriscar. A probabilidade usada é a que estava configurada no
            momento em que você fez o palpite — dá pra trocar o palpite quantas vezes quiser até a partida começar
            (o valor antigo é estornado e o novo é descontado). Depois que a partida começa, o palpite fica travado.
          </p>
          <p>
            <strong className="text-stone-800">Pontuação:</strong> acertando, você ganha{" "}
            <code className="mx-1 bg-stone-100 px-1.5 py-0.5 text-xs">fichas apostadas ÷ probabilidade</code> de volta — tanto
            em fichas (pra continuar apostando no bolão) quanto em pontos (pro ranking daquele bolão). Errando, as
            fichas apostadas são perdidas e você não ganha pontos.
          </p>
          <p>
            <strong className="text-stone-800">Premiação:</strong> ao final, o admin encerra o bolão e distribui
            Tackle (a moeda de verdade da plataforma, trocável na Loja) pras melhores posições, conforme a tabela de
            prêmios definida na criação do bolão. Em caso de empate em pontos, quem entrou primeiro no bolão fica na
            posição melhor.
          </p>
        </div>
      </section>

      <section className="mb-6 border border-stone-200 bg-paper p-5">
        <div className="mb-3 flex items-center gap-2">
          <Trophy className="h-4 w-4 text-stone-700" />
          <h2 className="font-serif text-lg font-bold text-stone-900">Ranking de Bolões</h2>
        </div>
        <p className="text-sm leading-relaxed text-stone-600">
          Cada bolão tem seu próprio ranking, visível em{" "}
          <Link to="/comunidade" className="text-stone-800 underline underline-offset-2">
            Comunidade → Ranking
          </Link>
          . A posição é só a soma de pontos ganhos dentro daquele bolão específico — não tem relação com o
          desempenho em outros bolões nem com a Liga EntreOdds descrita abaixo, e reseta do zero a cada novo bolão.
        </p>
      </section>

      <section className="mb-6 border border-stone-200 bg-paper p-5">
        <div className="mb-3 flex items-center gap-2">
          <Shield className="h-4 w-4 text-blue-600" />
          <h2 className="font-serif text-lg font-bold text-stone-900">Liga EntreOdds</h2>
        </div>
        <div className="space-y-3 text-sm leading-relaxed text-stone-600">
          <p>
            Diferente dos bolões, a Liga é uma <strong className="text-stone-800">carreira permanente</strong>, sem
            fichas nem data de fim. Ela mede o mesmo tipo de <strong className="text-stone-800">palpite público</strong>{" "}
            descrito acima (previsões livres, fora da economia de qualquer bolão) — mas em vez de um ranking único,
            você disputa divisões organizadas geograficamente, como num sistema de campeonato de futebol com acesso
            e rebaixamento.
          </p>
          <p className="flex items-start gap-2">
            <MapPin className="mt-0.5 h-3.5 w-3.5 flex-shrink-0 text-stone-400" />
            <span>
              <strong className="text-stone-800">Origem permanente:</strong> ao entrar na Liga, você escolhe seu
              país, estado, regional, microrregião e domicílio de origem — uma única vez. Essa escolha nunca muda
              depois, nem por você nem automaticamente, e é usada em toda promoção e rebaixamento pra sempre.
            </span>
          </p>
          <p>
            <strong className="text-stone-800">A pirâmide:</strong> Domicílio → Microrregião → Regional → Estadual →
            Nacional. Todo jogador começa na divisão Domicílio do seu próprio domicílio de origem — a única sem
            rebaixamento (é o piso da pirâmide).
          </p>
          <p>
            <strong className="text-stone-800">Pontuação:</strong> suas previsões públicas resolvidas durante a
            temporada somam pontos no grupo em que você está — o mesmo acerto que já alimenta sua{" "}
            <Link to="/reputacao" className="inline-flex items-center gap-1 text-stone-800 underline underline-offset-2">
              reputação e seu XP <ArrowRight className="h-3 w-3" />
            </Link>
            .
          </p>
          <p>
            <strong className="text-stone-800">Promoção e rebaixamento:</strong> ao fim de cada temporada, os
            melhores colocados de cada grupo sobem de divisão e os piores descem — as quantidades são definidas
            pela administração. Subir no topo do Domicílio leva à Microrregião; subir no topo da Nacional não leva a
            lugar nenhum, é o topo da pirâmide. Já descer de Microrregião, Regional, Estadual ou Nacional não tem uma
            "divisão de baixo" única — uma microrregião pode ter várias cidades, bairros ou até regiões menores —
            então o rebaixado volta direto para o{" "}
            <strong className="text-stone-800">Domicílio da sua origem permanente</strong>, nunca para um domicílio
            genérico ou de outra pessoa.
          </p>
          <p>
            <strong className="text-stone-800">Temporadas:</strong> duram um período definido pela administração
            (inicialmente 7 dias). O retorno dos últimos colocados ao domicílio de origem acontece só no
            encerramento da temporada.
          </p>
          <p>
            <strong className="text-stone-800">Recompensas:</strong> os primeiros colocados da Nacional recebem
            Tackle ao final da temporada, conforme valores definidos pela administração.
          </p>
          <p>
            Sua divisão atual, títulos e linha do tempo de promoções/rebaixamentos ficam permanentemente no seu{" "}
            <Link to="/configuracoes" className="text-stone-800 underline underline-offset-2">
              perfil público
            </Link>
            .
          </p>
        </div>
      </section>

      <div className="flex items-center gap-2 text-xs text-stone-400">
        <ShieldCheck className="h-3.5 w-3.5" />
        Dúvidas ou suspeita de comportamento indevido? Entre em contato com a administração do site.
      </div>
    </div>
  );
}
