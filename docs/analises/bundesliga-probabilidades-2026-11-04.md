# Bundesliga: probabilidades e acurácia

Retrato dos dados de 2026-11-04T20:10:27.826404+00:00, coletado em transação somente de leitura e isolamento REPEATABLE READ. Não foram alterados modelo, parâmetros ou registros no banco. Arquivos gerados nesta etapa são documentação e dados de análise.

O cadastro de temporadas antigas **não produz aprendizado automático no motor atual**. O serviço de previsão de partidas filtra a competição e a temporada da partida-alvo, além de exigir data anterior. O motor de projeção da liga também recebe somente resultados da temporada selecionada. Por isso, a inclusão isolada de outra temporada tem efeito direto de **0 ponto percentual** nas probabilidades do mesmo jogo, mantendo os demais dados e parâmetros iguais. Esta é uma consequência dos filtros do código, não uma medição de previsões arquivadas antes e depois da importação.

Não há registros em PredictionLog nem versões em ModelVersion no banco consultado. Não é possível reconstruir quanto cada previsão efetivamente publicada mudou ou afirmar uma melhora observada das previsões originais. A avaliação abaixo recalcula o motor atual retrospectivamente.

## Resultado da avaliação

Mercado: **resultado final 1X2 antes do jogo**, sem condicionamento pelo placar final. Acurácia significa escolher o resultado de maior probabilidade e verificar se aconteceu. Brier e log-loss medem a qualidade das probabilidades, com valores menores indicando menor erro.

| Temporada | Jogos avaliados | Acurácia | Brier 1X2 | Log-loss |
|---|---:|---:|---:|---:|
| 24/25 | 288 | 42,36% | 0,6267 | 1,0451 |
| 25/26 | 288 | 52,43% | 0,5909 | 0,9926 |
| 26/27 | 54 | 40,74% | 0,6713 | 1,1125 |

De 24/25 para 25/26, a acurácia aumentou **10,07 pontos percentuais**. O Brier caiu **5,71%** e o log-loss caiu **5,02%**. O mesmo motor teve melhor desempenho naquele conjunto de partidas; isso não demonstra aprendizado ou efeito causal da inclusão de histórico.

Em 26/27, os 54 jogos avaliáveis ainda não mostram melhora consistente. Nesse recorte, escolher sempre o mandante acertaria 46,30%, acima dos 40,74% do favorito do modelo. A referência uniforme de 1/3 para cada resultado tem Brier 0,6667 e log-loss 1,0986, também ligeiramente melhores que os valores atuais. São referências descritivas; 54 jogos não permitem uma conclusão firme sobre desempenho futuro.

## Como variou a distribuição de probabilidades

Médias das previsões dos jogos avaliados de cada temporada:

| Temporada | Mandante | Empate | Visitante |
|---|---:|---:|---:|
| 24/25 | 43,74% | 25,67% | 30,59% |
| 25/26 | 44,03% | 24,67% | 31,30% |
| 26/27 | 46,90% | 21,86% | 31,23% |

De 24/25 para 25/26: mandante +0,29 p.p., empate -1,00 p.p. e visitante +0,71 p.p. Essas médias correspondem a **jogos diferentes**. Não representam mudança da previsão do mesmo confronto causada pelo histórico adicional. A soma pode ficar ligeiramente abaixo de 100% pela cauda truncada de Poisson do motor, mantida sem renormalização nesta análise.

## Comparação na mesma faixa de rodadas

Para reduzir a diferença entre temporada completa e temporada em andamento, também foram comparadas somente as rodadas 3 a 8:

| Temporada | Jogos | Acurácia | Brier 1X2 |
|---|---:|---:|---:|
| 24/25 | 54 | 38,89% | 0,6559 |
| 25/26 | 54 | 50,00% | 0,5840 |
| 26/27 | 54 | 40,74% | 0,6713 |

Mesmo na mesma faixa, são adversários e contextos diferentes. O recorte atual não confirma melhora da qualidade probabilística.

## Método e conferências

Foram encontrados 306 jogos regulares encerrados em 24/25, 306 em 25/26 e 72 em 26/27. O mínimo de dois jogos anteriores por equipe excluiu as duas primeiras rodadas de cada edição: 288 + 288 + 54 = **630 avaliações**. Quatro confrontos de playoffs foram separados, usando os participantes da classificação principal. Há três registros agendados em 25/26 além dos jogos encerrados; não entraram no teste.

O teste reaproveitou as funções reais de coleta, força, lambdas, matriz e mercados do motor, com dados carregados em memória. Preservou os filtros de competição, temporada e data, as configurações atuais, o contexto de mando e as estatísticas armazenadas. Três previsões, uma por temporada, foram conferidas contra o serviço original no mesmo snapshot: diferença máxima zero. A seleção de dados usa a data do jogo como no código atual; não constitui arquivo histórico dos instantes em que cada estatística ficou disponível.

Brier usado: média da soma de (probabilidade − indicador do resultado)² para as três classes, escala 0 a 2. Não é a versão binária de Brier armazenada por resultado em PredictionLog. Log-loss: média de −ln(probabilidade atribuída ao resultado real). Não foram simulados retornos financeiros.

A cobertura de xG também difere: ambas as equipes tinham xG estritamente positivo em 242/306 jogos de 24/25, 306/306 de 25/26 e 71/72 de 26/27. Isso é um indicador de preenchimento, não prova de que cada zero seja ausência. A coleta ainda preenchia 24/25 durante a investigação; as métricas finais foram fechadas sobre uma leitura consistente. Os dados históricos podem receber correções posteriores. Esses fatores impedem atribuir as diferenças exclusivamente à qualidade do modelo.

## Conclusão prática

Os dados adicionais permitem testar melhor o motor, mas ele ainda não os usa para aprender entre temporadas. Houve melhora retrospectiva de 24/25 para 25/26; ela não se mantém no início de 26/27. Para medir evolução real, será necessário arquivar previsões anteriores ao início dos jogos e avaliar versões em um conjunto temporal reservado. Esta etapa não implementou esse mecanismo nem ajustou parâmetros.

Probabilidades de título, classificação e rebaixamento usam outro motor e não foram avaliadas pelos números desta análise. A existência de duas temporadas completas permite preparar esse teste separadamente; não autoriza transferir a acurácia 1X2 para esses eventos.

[Resultados individuais, configurações, exclusões e hashes do código consultado](bundesliga-probabilidades-2026-11-04.json).

Referências locais: apps/predictions/services.py (filtros e pipeline); apps/predictions/collector.py (agregação); apps/predictions/engine.py (probabilidades); apps/sofascore/season_forecast.py (escopo da projeção da liga). Nenhuma chamada ao modelo em modo ao vivo ou importação de novas partidas foi usada no teste.
