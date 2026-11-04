# Probabilidades de campeonatos mistos e copas — definição do método

Estado (04/11/2026): **decisões tomadas** — prior entre ligas por coeficientes UEFA/CONMEBOL; probabilidade de título desde
o início; primeiro formato implementado: **Campeonato Paranaense** (`apps/predictions/tournament_sim.py`,
`apps/sofascore/tournament_forecast.py`). Falta: copas puras, UEFA, CONMEBOL, Paulistão e Paranaense 2ª divisão, e o prior entre ligas.

### Paranaense 2026 (REC oficial da FPF, arts. 8 a 13, conferido no PDF)
12 clubes em 2 grupos de 6; cada time enfrenta os 6 do outro grupo (turno único); 4 primeiros de cada grupo vão às quartas
(1º×4º e 2º×3º **dentro do grupo**), semifinal também dentro do grupo, final entre os campeões. Os 4 eliminados (5º e 6º de
cada grupo) são ranqueados pelos pontos da 1ª fase e disputam o **descenso** (1º×4º e 2º×3º do ranking); os 2 perdedores caem.
Todos os confrontos são de ida e volta: vence quem somar **mais pontos nos dois jogos**; empate em pontos → **saldo de gols**
nos dois jogos; persistindo → **pênaltis direto** (sem prorrogação, sem gol fora). A volta é do melhor ranqueado (pontos
acumulados). Conferido contra os 9 confrontos reais de 2026: a regra acerta todos (3 decididos nos pênaltis). Em jogos de ida e
volta sem gol fora, "pontos → saldo" e "agregado de gols" escolhem sempre o mesmo vencedor.
Não confirmado: desempate da tabela dos grupos (remete ao RGCP; usamos pontos, vitórias, saldo, gols pró).
Backtest (`tournament_forecast.backtest`): erro de Brier médio cai de 0,17 (antes dos jogos) para 0,02 (antes da final).

### Paulistão Série A1 2026 (REC oficial da FPF, arts. 9 a 16, conferido no PDF)
16 clubes, turno único (8 jogos cada); 8 primeiros às quartas, 2 últimos rebaixados. Desempate: vitórias, saldo, gols pró,
cartões (menos vermelhos, menos amarelos) e sorteio — cartões e sorteio não são modelados. Quartas em jogo único (1º×8º, 2º×7º,
3º×6º, 4º×5º; melhor colocado em casa); semifinal em jogo único por **melhor campanha** (pontos de todas as fases): 1ª×4ª e 2ª×3ª;
empate em quartas/semifinal vai direto aos pênaltis. Final em jogo único ou ida e volta ("conforme alinhamento FPF–CBF"): em ida e
volta vence quem somar mais pontos e, empatando, o jogo de volta é decidido nos pênaltis (sem saldo). O melhor campanha joga a
primeira partida fora e a segunda em casa. Validação: a partir só da tabela, o motor reproduz os 4 confrontos de quartas reais
de 2026; o resultado final (campeão Palmeiras, rebaixados Velo Clube e Ponte Preta) sai do mesmo motor. Obs.: o Sofascore lista
o jogo adiado e o remarcado; o código usa o disputado.

### Probabilidade original e temporadas anteriores
- **Probabilidade original**: para cada confronto já iniciado, o modelo é refeito com **só o que se sabia antes do primeiro jogo
  dele** (jogos da fase de pontos e de confrontos anteriores com data anterior) e a chance de avançar é simulada com o mando real.
  A tela mostra "Probabilidade original de avançar" e "Avançou: X" em vez de 100%/0%. Função: `original_tie_probabilities`.
- **Calibração**: `python manage.py backtest_forecast` calcula, por temporada e no total, Brier, log-loss e a frequência real por
  faixa de probabilidade (confronto a confronto) e o erro por ponto da temporada (antes dos jogos, após N jogos, após as quartas...).
- **Receber temporadas anteriores**: nada está preso a uma temporada. Cadastre a temporada (TrackedLeague) e colete; o perfil vale
  para qualquer `season_id` do campeonato. Se o regulamento mudou entre edições, use `PROFILES[id]['seasons'] = {season_id: {campos}}`
  (ex.: outra `rule_note`, outro `spec`). Depois rode `backtest_forecast` de novo: as novas temporadas entram no resumo.
- **Leitura honesta (2026, 16 confrontos)**: Brier 0,252 contra 0,250 de quem chuta 50% — sem sinal estatístico de ganho ainda;
  amostra pequena demais para concluir. Só retirar o rótulo "experimental" com várias temporadas (centenas de confrontos).

## 1. O que existe hoje
`apps/predictions/season_forecast.py` + `apps/sofascore/season_forecast.py` projetam **apenas ligas de pontos corridos**:
forças ofensiva e defensiva por time (Gamma-Poisson, ajustada pelos adversários, `PRIOR_GAMES = 6`), 3000 simulações dos jogos
restantes, desempate por critérios configuráveis, colunas de zona (campeão, vagas) e "certezas matemáticas" (0%/100% só quando
provado). Copas, fases de grupos e mistos retornam `available: False`. A previsão de **uma partida** (1X2, Poisson) já existe e
serve de base para tudo abaixo.

## 2. Princípio
Um único motor Monte Carlo, composto por **etapas** (stages) descritas numa especificação do formato. Cada simulação percorre
as etapas na ordem; o resultado de uma etapa alimenta a seguinte. As probabilidades finais são a frequência com que cada time
chega a cada ponto (classificar, chegar às quartas, final, título).

Etapas disponíveis:

| Etapa | Uso | Resultado |
|---|---|---|
| `table` | pontos corridos, fase única (Paulistão 1ª fase, UEFA fase de liga) | classificação final |
| `groups` | fase de grupos (Libertadores, Sudamericana) | classificação por grupo + melhores 3ºs |
| `ties` | mata-mata (1 ou 2 jogos) | vencedor de cada confronto |

Um campeonato é uma lista de etapas. Exemplos:
- **Copa do Brasil / FA Cup / DFB Pokal / Taça / Copa del Rey / Coupe**: `ties` → `ties` → … → final.
- **Paulistão A1**: `table` (8 rodadas, 16 times) → `ties` (top 8, chave fixa 1×8, 2×7…) → final.
- **Champions/Europa/Conference**: `table` (36 times, calendário parcial) → `ties` playoff (9–24) → `ties` oitavas (1–8 + vencedores) → … → final.
- **Libertadores/Sudamericana**: `groups` → `ties` (oitavas…) → final.

## 3. Força dos times
1. **Dentro de uma competição**: o modelo atual (ataque/defesa por time, ajuste por adversário, incerteza Gamma).
2. **Entre competições ou divisões** (copas nacionais, UEFA, CONMEBOL): cada time recebe `força = força na própria liga + efeito
   da liga`. O efeito da liga é estimado com os **jogos entre ligas diferentes** da própria competição (regressão de Poisson com
   efeito de liga). No início da temporada, quando há poucos jogos cruzados, usa-se um prior de liga (ex.: coeficientes UEFA /
   CONMEBOL) com peso que cai conforme os jogos cruzados aparecem. **Decisão pendente**: fonte do prior (ver seção 9).
3. **Prior mais forte** que o da liga (`PRIOR_GAMES` maior), porque cada time joga poucas partidas na copa; peso decrescente no
   tempo (jogos recentes valem mais).
4. **Mando**: fator de mando estimado por competição; **final em campo neutro** usa fator 1 (sem mando).
5. Sem reputação histórica do clube, como hoje: só dados da temporada e o prior de liga declarado.

## 4. Confrontos de mata-mata (`ties`)
Parâmetros por rodada, vindos de `format_config`: `legs` (1 ou 2), `extra_time` (sim/não), `two_leg_rule`, `neutral`.

- **Jogo único**: gols em 90' (Poisson). Se empatar: prorrogação, se a regra tiver (`extra_time`), com taxa de gols de 1/3 da
  do tempo normal, reduzida em ~10% pelo cansaço; se ainda empatar (ou se não houver prorrogação), **pênaltis**.
- **Dois jogos**: simula os dois (ida e volta, mandos invertidos) e decide conforme `two_leg_rule`:
  - `aggregate_et_pens` (UEFA, Coppa Italia/Copa del Rey/EFL Cup semifinais): agregado → prorrogação na volta → pênaltis; **sem gol
    fora**.
  - `points_gd_pens` (Copa do Brasil fases de ida e volta): pontos → saldo de gols → pênaltis, **sem prorrogação**.
- **Pênaltis**: 50% para cada lado, com inclinação pequena e limitada (máx. 52–53%) para o mais forte. A evidência de que a
  disputa é quase sorteio é forte; evitamos superestimar.
- **Confronto em andamento**: o resultado da ida (ou o placar ao vivo) condiciona a simulação, como já é feito nas ligas.
- **Resultado oficial** de confrontos já decididos nunca é simulado de novo.

## 5. Resolução da chave
- **Confrontos conhecidos** (vêm de `cuptrees`/rodadas do Sofascore): usados como estão.
- **Rodadas futuras sem sorteio feito**:
  - `fixed_bracket` (chave predeterminada: Paulistão, UEFA oitavas em diante, mata-mata da Libertadores): os caminhos são
    definidos pela posição; a simulação segue a chave.
  - `open_draw` (Copa do Brasil, FA Cup, DFB Pokal, Taça, Coupe, Copa del Rey): sorteio uniforme entre os sobreviventes,
    respeitando só restrições declaradas (cabeças de chave, mando por divisão). Aviso na tela: "os cruzamentos futuros dependem
    de sorteio".
  - `seeded_pots` (UEFA playoff 9–24, oitavas com 1–8 como cabeças): pareamento por potes conforme o regulamento.
- **Byes**: o time com folga passa à rodada seguinte sem jogo.

## 6. Fases de pontos e grupos (`table`, `groups`)
- Mesma simulação das ligas de hoje, mas com **calendário real dos jogos restantes** (a UEFA não tem turno completo: cada time
  joga 8 jogos), em vez de reconstruir confrontos.
- Desempate pelos critérios do regulamento da competição (`tiebreak_criteria`).
- **Passagem de fase** por regras de posição: `top_n`, melhores 3ºs (grupos), faixas (UEFA 1–8 direto, 9–24 playoff, 25+ fora).
- **Regra do projeto**: só jogos da fase de pontos entram nessa tabela (corrigido em `provisional_standings`; o simulador do
  site também precisa respeitar isso).

## 7. Resultados exibidos
Por time, as colunas vêm da especificação do formato, por exemplo: `Classificado às quartas`, `Semifinal`, `Final`, `Campeão`;
nas fases de tabela, também as faixas (`Oitavas direto`, `Playoff`, `Eliminado`). Por confronto de mata-mata: **chance de
avançar** (inclui prorrogação e pênaltis), além do 1X2 dos 90' que já existe.
- `0%`/`100%` só quando **provados** (time já eliminado ou já classificado por resultado oficial); caso contrário, `<0,1%`/`>99,9%`,
  como nas ligas.
- Sempre rotulado como estimativa estatística, não garantia (alinhado à política do produto: sem apostas).

## 8. Implementação (ordem sugerida)
1. **Especificação do formato** (`format_config.stages`) e perfis por competição, como o `PROFILES` atual. Reaproveitar o que já
   foi pesquisado de regras (Copa do Brasil, Taça, EFL Cup, DFB Pokal, Coppa, Coupe, Copa del Rey, UEFA, CONMEBOL).
2. `ties`: simulador de confronto + testes (probabilidades de pênaltis, agregado, regras por competição).
3. Copas puras (mais simples, sem etapa de tabela): Copa do Brasil, FA Cup, DFB Pokal, Taça, Coupe, Copa del Rey, Coppa Italia.
4. Mistos: Paulistão e Paranaense (tabela → chave), depois UEFA (fase de liga com calendário parcial → playoff → oitavas) e
   Libertadores/Sudamericana (grupos → chave).
5. Efeito de liga (força entre divisões) para as copas que misturam divisões; antes dele, copas puras usam só o prior.
6. Integração: `forecast_worker` recalcula após cada sincronização; cache por impressão digital (como hoje); frontend lê as
   colunas dinâmicas na tabela e mostra a árvore com chances por confronto.
7. **Versão do modelo** nova (`MODEL_VERSION`), marcada `experimental` até a validação da seção 9.

## 9. Validação e decisões pendentes
- **Validação**: backtest nas temporadas já coletadas (log-loss/Brier do 1X2 e da chance de avançar, curvas de calibração por
  faixa). Só retirar o rótulo "experimental" depois disso.
- **Decisão 1 — prior entre ligas**: usar coeficientes UEFA/CONMEBOL (precisam de fonte pública citável) ou só estimar com os
  jogos cruzados da própria temporada (mais simples, mais ruidoso no começo).
- **Decisão 2 — sorteios abertos**: mostrar probabilidade de título já nas primeiras rodadas (incerta, depende do sorteio) ou só
  a partir das oitavas/quartas.
- **Decisão 3 — escopo da primeira entrega**: copas puras primeiro (menos risco) ou o Paulistão/Paranaense (formato misto mais
  simples, já em coleta).
