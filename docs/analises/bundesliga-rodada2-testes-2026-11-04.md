# Bundesliga: segunda rodada de testes

04/11/2026. Foram testadas **46 configurações adicionais**, com quatro períodos temporais de validação e teste, usando uma entrada congelada de **990 jogos de quatro temporadas**. O agregado comparável contém **495 jogos e todos os seus 130 empates reais**. Não houve alteração no código ou nos parâmetros de produção.

A estratégia escolhida pelo acerto da validação passou de **46,26% para 49,90%**, ganho de **3,64 pontos percentuais ou 18 acertos**. As alternativas não demonstraram a meta de pelo menos 70% de acerto 1X2. A estratégia que priorizou empates identificou mais empates, mas perdeu acerto no conjunto de jogos.

## Entrada e integridade

A temporada 23/24 passou a estar disponível após a investigação anterior e agora entra como histórico. Foram excluídos os playoffs de rebaixamento, preservando apenas os participantes da classificação regular de cada edição.

| Temporada | Jogos encerrados regulares | Jogos com a métrica xG identificada no relatório de estatísticas |
|---|---:|---:|
| 23/24 | 306 | 271 |
| 24/25 | 306 | 305 |
| 25/26 | 306 | 306 |
| 26/27 | 72 | 71 |

A presença da chave expectedGoals é um critério mais específico que presumir ausência a partir de todo valor zero. O experimento com xG usa as colunas numéricas armazenadas e esse indicador de presença; não reconstrói o instante histórico da publicação de cada estatística. Correções posteriores dos dados continuam possíveis.

O banco foi lido com isolamento REPEATABLE READ e transação READ ONLY. A previsão do motor atual foi recalculada sobre esse retrato, usando suas funções reais e dependências carregadas em memória. Três casos, um por edição avaliada, conferiram com o serviço original no mesmo retrato: diferença máxima zero. O modelo de referência desta rodada não foi simplesmente copiado do relatório anterior, cuja cobertura estava sendo preenchida.

## Separação temporal

Cada período escolhe seus parâmetros usando somente jogos anteriores ao bloco de teste. Quando os resultados de um bloco já estão no passado, podem informar a escolha do bloco seguinte. Os blocos de teste não se repetem. São políticas de seleção sequencial, não um único modelo escolhido depois de ver todo o agregado.

Os cortes seguem datas reais do calendário, tomando o primeiro início da segunda metade da edição como fronteira. Isso importa para partidas adiadas: três jogos de 25/26 que pertenciam a rodadas anteriores ficaram cronologicamente no bloco posterior. A divisão dessa temporada tornou-se 132/156 jogos elegíveis, em vez de 135/153 por número da rodada. Não se colocou o resultado de um jogo adiado no treino de uma previsão feita antes dele.

- F1: validação no primeiro período de 24/25; teste no segundo.
- F2: validação no segundo período de 24/25; teste no primeiro de 25/26.
- F3: validação no primeiro período de 25/26; teste no segundo.
- F4: validação no segundo período de 25/26; teste nos jogos elegíveis de 26/27 já encerrados.

Os ajustes Poisson usam dados anteriores ao primeiro início da rodada menos três horas. Elo só incorpora um resultado três horas após o início registrado da partida. A margem é uma aproximação conservadora; não substitui uma fonte arquivada de horários reais do apito final. O modelo atual mantém seu filtro original baseado na data de início; essa diferença está registrada no JSON.

As temporadas já tinham sido examinadas antes, de modo que estes testes continuam sendo exploratórios retrospectivos. Não se apresenta a repetição da análise como validação em dados inteiramente inéditos.

## Configurações comparadas

As 46 configurações incluem uma referência atual, 21 variantes Poisson, 16 variantes Elo com empate explícito e oito ajustes de peso do empate. Foram comparados:

- Histórico limitado à temporada, contra histórico entre temporadas.
- Janelas máximas de 180, 365 e 730 dias, com diferentes velocidades de perda de peso.
- Ataque, defesa e vantagem de mando regularizados.
- Uso de gols; mistura de gols e xG apenas onde a métrica está identificada; controle que mistura xG ausente como zero.
- Correção de placares baixos com rho 0, −0,05 e −0,10; não é uma reprodução completa da estimação Dixon–Coles.
- Retenção da força Elo entre temporadas, parâmetros de empate e multiplicadores de empate previamente definidos.

Nenhuma escalação ou informação de desfalque posterior ao início foi usada como se fosse entrada anterior ao jogo. Esta rodada não afirma ter validado essas informações como preditores, e não treinou um novo modelo com elas.

## Resultado agregado em jogos iguais

Acerto significa escolher uma única opção entre mandante, empate e visitante. Todo empate real previsto como vitória é erro. O Brier abaixo soma os erros quadráticos das três classes por jogo; menor é melhor.

| Estratégia | Acertos | Taxa geral | Empates acertados | Palpites de empate | Brier |
|---|---:|---:|---:|---:|---:|
| Motor atual | 229/495 | 46,26% | 0/130 | 1 | 0,6208 |
| Seleção por acerto geral | 247/495 | 49,90% | 2/130 | 6 | 0,6067 |
| Seleção pela média de acerto das três classes | 237/495 | 47,88% | 18/130 | 65 | 0,6099 |
| Seleção com prioridade aos empates | 220/495 | 44,44% | 41/130 | 152 | 0,6233 |

A seleção por acerto usa, na ordem, acurácia na validação, média do acerto das três classes e menor Brier. A seleção balanceada prioriza a média do acerto das três classes, em vez da frequência total de acertos. A prioridade aos empates procura recuperar pelo menos 15% dos empates na validação com uma acurácia geral no máximo dois pontos abaixo da referência naquele bloco; na falta de candidato elegível, usa a seleção por acerto. Esse último fallback foi necessário em F1. As restrições são aplicadas à validação, não garantidas no teste.

A estratégia balanceada acertou 18 dos 130 empates reais, com 65 palpites de empate: precisão de 27,69% nesses palpites. A estratégia de prioridade aos empates identificou 41 dos 130, mas precisou de 152 palpites de empate, com precisão de 26,97%. Por isso, aumentar o número de palpites de empate não bastou para melhorar o total.

## Estabilidade por período

| Período | Jogos de validação | Jogos de teste | Motor atual | Seleção por acerto | Modelo escolhido antes do teste |
|---|---:|---:|---:|---:|---|
| F1 | 135 | 153 | 36,60% | 41,83% | history_xg_missing_preserved_rho-0.1_draw1.3 |
| F2 | 153 | 132 | 51,52% | 56,06% | history_730d_fast_decay_rho-0.1 |
| F3 | 132 | 156 | 53,21% | 52,56% | elo_K20.0_C0.8_N1.0 |
| F4 | 156 | 54 | 40,74% | 50,00% | history_365d_goals_rho-0.1 |

O ganho não foi uniforme: F3 apresentou leve piora, apesar do ganho agregado. Um bootstrap pareado por edição/rodada, com 5.000 reamostragens e semente fixa, produziu um intervalo ilustrativo de 95% para a diferença de acerto entre **+0,20 e +7,07 pontos percentuais**. Esse cálculo não refaz a seleção dos modelos em cada reamostragem e não incorpora toda a dependência temporal ou o efeito das investigações anteriores. É uma medida exploratória de incerteza, não certificação de desempenho futuro.

## O que os controles mostraram

Nos controles fixos, o Poisson apenas com gols da mesma temporada acertou 49,09%. Usando até 730 dias de histórico, chegou a 51,52% no mesmo conjunto. Esses resultados ajudam a isolar o uso do histórico dentro dessa família; são controles descritivos e não autorizam escolher retrospectivamente o maior valor como se tivesse vencido uma validação independente.

A mistura com xG identificado não elevou o acerto em relação ao controle de gols, embora tenha reduzido o Brier: 50,30% e Brier 0,6038, contra 51,52% e 0,6074 do histórico de gols. O controle que tratou ausência como zero ficou em 50,51% e Brier 0,6031; portanto, esta amostra não demonstrou ganho numérico ao preservar ausência nessa configuração. Distinguir ausência de zero continua sendo necessário para representar corretamente os dados, mas não se inventa um ganho de acurácia que o teste não mostrou.

Os dados atuais não sustentam que aumentar o histórico, alterar o peso do empate ou acrescentar xG isoladamente levará o modelo de aproximadamente 50% a 70%. Em 495 jogos, seriam necessários pelo menos 347 acertos para alcançar 70%; a seleção por acerto teve 247.

## Previsões futuras congeladas

Foram guardadas previsões experimentais antes dos nove jogos da rodada 9, programados para 06–08/11/2026. A preparação foi registrada em **2026-11-04T22:06:17.241854+00:00**, antes do início de todos eles. As três políticas foram escolhidas usando apenas os 54 jogos elegíveis já encerrados de 26/27. As políticas de acerto e de média por classe escolheram o mesmo Elo nesta seleção; a política de empate escolheu outro candidato. Não se afirma que existam três modelos distintos nesse arquivo.

Probabilidades da política escolhida por acerto, na ordem mandante/empate/visitante:

| Confronto | Mandante | Empate | Visitante | Palpite experimental | Resultado |
|---|---:|---:|---:|---|---|
| Hamburger SV × Borussia M'gladbach | 49,13% | 22,43% | 28,45% | Hamburger SV | Pendente |
| 1. FSV Mainz 05 × FC Bayern München | 13,00% | 17,97% | 69,02% | FC Bayern München | Pendente |
| RB Leipzig × FC Augsburg | 57,74% | 21,01% | 21,24% | RB Leipzig | Pendente |
| SC Paderborn 07 × Eintracht Frankfurt | 41,15% | 23,03% | 35,81% | SC Paderborn 07 | Pendente |
| Borussia Dortmund × SV 07 Elversberg | 63,25% | 19,70% | 17,05% | Borussia Dortmund | Pendente |
| VfB Stuttgart × SV Werder Bremen | 48,81% | 22,47% | 28,72% | VfB Stuttgart | Pendente |
| 1. FC Köln × Bayer 04 Leverkusen | 22,72% | 21,38% | 55,90% | Bayer 04 Leverkusen | Pendente |
| SC Freiburg × 1. FC Union Berlin | 57,16% | 21,13% | 21,71% | SC Freiburg | Pendente |
| TSG Hoffenheim × FC Schalke 04 | 49,89% | 22,33% | 27,77% | TSG Hoffenheim | Pendente |

Os resultados reais permanecem nulos, com estado pendente. A avaliação deverá conservar as previsões originais, comparar todas as partidas da lista após resultados finais confirmados e manter estados explícitos para adiamentos/cancelamentos. Nove jogos são uma primeira amostra, insuficiente para comprovar uma taxa estável de 70%. Não foi configurado acompanhamento automático, não houve gravação de previsões no banco e nenhuma porcentagem foi alterada na interface.

## Artefatos

- [Entrada congelada e conferências do serviço original](bundesliga-rodada2-entrada-2026-11-04.json).
- [Resultados, parâmetros por período, matrizes de confusão e corte de treino](bundesliga-rodada2-resultados-2026-11-04.json).
- [Previsões futuras originais, horário e hashes](bundesliga-rodada2-previsoes-futuras-2026-11-04.json).
- [Lista original dos próximos jogos](bundesliga-rodada2-proximos-jogos-2026-11-04.json).

As 11 conferências de integridade passaram: unicidade e cobertura dos jogos, períodos sem repetição de teste, validação anterior ao teste, cortes de treino, hashes, vetores probabilísticos, reconciliação de métricas, conferência do motor original e previsões futuras anteriores ao início com resultados ainda pendentes. Os cálculos foram executados de forma transitória, preservando a instrução de não criar código de aplicação nesta etapa.
