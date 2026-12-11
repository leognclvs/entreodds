# Bundesliga: investigação para melhorar o acerto, incluindo empates

04/11/2026. **A meta de pelo menos 70% de acerto geral 1X2 não foi demonstrada.** Foram examinadas 78 configurações experimentais. Os representantes escolhidos na validação ficaram entre 49,67% e 54,90% no conjunto posterior de 153 jogos. A análise gerou apenas documentos e dados: nenhum motor, configuração ou registro de produção foi alterado.

## O que conta como acerto

Uma previsão escolhe exatamente um dos três resultados dos 90 minutos mais acréscimos: vitória do mandante, empate ou vitória do visitante. Todo jogo do recorte entra no denominador; empate real previsto como vitória é erro. A meta do usuário é 70% neste critério. Não foi substituída por dupla chance, acerto de placar ao vivo, exclusão de empates ou exclusão silenciosa de jogos difíceis.

O modelo atual atribui probabilidade ao empate, mas raramente o escolhe como resultado mais provável. No retrospecto anterior, 25/26 tinha 71 empates em 288 jogos avaliados; houve apenas uma previsão de empate e nenhum acerto dessa classe. Em 26/27, foram 13 empates nos 54 jogos avaliáveis e nenhuma previsão de empate. Isso identifica uma limitação para quem quer acertar essa classe, mas não prova sozinho descalibração: uma classe pode ocorrer com frequência sem ser a mais provável em cada jogo.

## Desenho do experimento

Entrada: 684 resultados regulares, correspondentes a 306 + 306 + 72 jogos de três edições. A comparação usa os mesmos 630 jogos elegíveis do relatório anterior, excluindo o início sem histórico mínimo. As probabilidades do motor atual foram mantidas no snapshot anterior, sem recalcular silenciosamente o ponto de referência enquanto a coleta preenche estatísticas.

- Treino inicial e desenvolvimento das forças: 24/25. O classificador supervisionado usou 288 exemplos dessa edição.
- Escolha de parâmetros: rodadas 3–17 de 25/26, 135 jogos.
- Teste posterior sem escolher parâmetros pelos seus resultados: rodadas 18–34 de 25/26, 153 jogos.
- Auditoria adicional: rodadas 3–8 de 26/27, 54 jogos.

Elo atualiza forças com resultados anteriores; jogos no mesmo horário são previstos antes de aplicar seus resultados. O Poisson ajusta ataque, defesa e mando em cada rodada usando somente jogos anteriores ao primeiro início da rodada, com margem de três horas e ponderação temporal. Não usa o placar do jogo-alvo ou dados das rodadas seguintes. Não se trata de modelos congelados durante toda a temporada: o aprendizado sequencial com resultados já encerrados é permitido.

A separação temporal evita treinar com os resultados que serão avaliados; a [documentação de validação cruzada](https://scikit-learn.org/stable/modules/cross_validation.html#time-series-split) explica por que dados temporais exigem esse cuidado. Entretanto, as métricas agregadas dessas temporadas já tinham sido vistas na análise anterior. Há múltiplas tentativas e reutilização da validação, inclusive na combinação dos modelos. Portanto, este é um estudo retrospectivo exploratório; não equivale a uma certificação prospectiva em jogos futuros.

## Alternativas efetivamente testadas

| Família | Variações |
|---|---|
| Referência atual | 1, sem alteração. |
| Reponderação de probabilidades | 12 combinações de temperatura e multiplicador de empate. Não é calibração certificada. |
| Elo com empate explícito | 36 combinações de atualização, mando, parâmetro de empate e retenção da força entre temporadas. |
| Poisson com ataque/defesa | 12 combinações: meias-vidas de 180/365 dias, regularização 3/10 e correção dos placares baixos com rho 0/−0,05/−0,10. |
| Combinação | 5 misturas dos representantes escolhidos na validação. |
| Classificador multinomial | 12 combinações de regularização e peso de treino dos empates; entradas com probabilidades dos modelos e diferença de forças. |

Os ajustes de placares baixos usam a forma de correção proposta no [artigo de Dixon e Coles](https://www.ajbuckeconbikesail.net/wkpapers/Airports/MVPoisson/soccer_betting.pdf). Este experimento é uma aproximação: o ajuste de ataque/defesa usa Poisson regularizado e a correção rho é escolhida em grade, não por uma reprodução integral da estimação do artigo. O uso de Elo como base para futebol tem precedente no [estudo de Hvattum e Arntzen](https://www.sciencedirect.com/science/article/pii/S0169207009001708); os resultados daquele estudo não são transferidos para esta amostra.

Dentro de cada família, a seleção priorizou acurácia na validação, seguida da média dos acertos por classe e, em caso de empate, Brier menor. Para o classificador multinomial também foi avaliada a seleção pela média por classe; ela escolheu a mesma configuração. Nenhum parâmetro foi escolhido usando os 153 jogos de teste ou os 54 da auditoria atual. Entre todos os representantes, o escolhido na validação foi **elo_K40.0_H40.0_D0.6_C0.8**.

## Resultados comparáveis

| Alternativa | Validação: 135 jogos | Teste: 153 jogos | Empates acertados no teste | Brier no teste | Auditoria 26/27: 54 jogos |
|---|---:|---:|---:|---:|---:|
| Motor atual | 51,85% | 52,94% | 0/40 | 0,5931 | 40,74% |
| Elo com probabilidade explícita de empate | 57,04% | 54,25% | 0/40 | 0,5953 | 51,85% |
| Poisson com histórico entre temporadas | 54,81% | 54,90% | 0/40 | 0,5914 | 50,00% |
| Reponderação da probabilidade de empate | 51,85% | 49,67% | 2/40 | 0,5962 | 40,74% |
| Classificador de três resultados | 54,81% | 49,67% | 1/40 | 0,6153 | 42,59% |
| Combinação Elo + Poisson | 55,56% | 53,59% | 0/40 | 0,5915 | 50,00% |

O Poisson teve 84 acertos no teste, contra 81 do motor atual. O Elo, escolhido na validação antes de consultar o teste, teve 83. Não se deve substituir retrospectivamente o vencedor da validação pelo maior resultado de teste e apresentar a diferença como uma estimativa imparcial.

Para o Elo, 11 jogos passaram de erro para acerto e nove fizeram o caminho inverso: ganho líquido de apenas dois acertos nos 153 jogos. Na auditoria de 26/27, foram nove melhoras e três pioras, ganho líquido de seis em 54. São sinais de utilidade do histórico entre temporadas, ainda insuficientes para prometer uma taxa estável. O intervalo de Wilson ilustrativo de 95% do acerto de teste do Elo fica em aproximadamente 46,35%–61,94%; ele não corrige dependência entre jogos ou a seleção entre modelos.

## O que aconteceu com os empates

Os representantes de Elo e Poisson selecionados por acurácia continuaram sem escolher empate como palpite no teste. Isso não elimina o empate de suas probabilidades, mas significa que o ganho global não resolveu a identificação dessa classe.

A reponderação dos empates acertou dois dos 40 empates reais do teste, escolhendo empate em 11 jogos; sua acurácia geral caiu de 52,94% para 49,67%. O classificador de três resultados acertou um empate em sete palpites de empate e também ficou em 49,67%. Portanto, elevar artificialmente a frequência de palpites de empate não apresentou melhora suficiente. É necessário avaliar simultaneamente precisão dos palpites de empate, fração dos empates reais recuperados e desempenho das outras classes. A [documentação de métricas por classe](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.recall_score.html) fundamenta essa distinção.

A calibração de probabilidades também não é uma promessa de maior taxa de acerto: ajustar temperatura preserva a ordenação das classes quando aplicado sozinho. É possível melhorar probabilidades sem mudar o favorito. Ver [documentação de calibração](https://scikit-learn.org/stable/modules/calibration.html).

## O filtro que ultrapassou 70%

No Elo selecionado, exigir probabilidade máxima de pelo menos 70% deixou 15 jogos dos 153 de teste: 11 acertos, ou **73,33% com cobertura de apenas 9,80%**. Os três empates reais nesse subconjunto foram erros. Isso não atende à meta de acerto geral incluindo empates. O intervalo de Wilson de 95% é amplo, aproximadamente 48,05%–89,10%, e nem esse subconjunto sustenta uma garantia de 70%.

A curva de cobertura foi calculada com limiares previamente fixados de 50%, 60%, 70% e 80%, apenas como diagnóstico. Não foi implantado um filtro nem escolhido um limiar por resultado de teste. Na auditoria atual, o limiar de 70% selecionou somente um jogo, quantidade insuficiente para qualquer conclusão.

## Prioridades para a próxima etapa

| Prioridade | Trabalho proposto | Como verificar se ajudou |
|---|---|---|
| 1 | Registrar previsões, horário, disponibilidade das entradas e versão antes de cada jogo; conservar correções e resultado final. | Um histórico auditável de previsões reais, sem depender de reconstrução com estatísticas corrigidas depois. |
| 2 | Distinguir estatística desconhecida de zero e usar indicadores de cobertura; conferir efetividade dos parâmetros de janela e decaimento. | Comparar erro em jogos com cobertura completa e incompleta; nenhuma substituição automática de xG ausente por xG zero sem tratamento. |
| 3 | Ajustar forças usando temporadas anteriores, identidade estável dos times, peso menor para dados antigos e tratamento de promovidos. | Testar ganho fora do treino; os experimentos de Elo/Poisson já fornecem um ponto de partida, ainda sem promoção para produção. |
| 4 | Tratar empate como classe explícita e incorporar diferença de forças, ritmo esperado e dependência de placares baixos; medir precisão e recuperação dos empates separadamente. | Aumentar acertos de empate sem uma queda desproporcional nas outras classes ou piora das probabilidades. Não impor que a quantidade de palpites replique a frequência observada. |
| 5 | Ampliar o histórico e validar entradas anteriores ao jogo, como descanso, escalações e desfalques, quando houver fonte confiável com horário conhecido. | Validação por várias janelas temporais e ganho incremental de cada grupo de entradas. Sem isso, mais variáveis podem apenas ajustar ruído em uma amostra pequena. |
| 6 | Comparar com odds coletadas e carimbadas antes do jogo, removendo a margem de forma explícita. | Referência externa no mesmo conjunto de jogos e no mesmo instante. Nesta entrada, nenhum dos 684 jogos tinha as três odds de resultado preenchidas e utilizáveis. |

O uso de dados adicionais depende de disponibilidade e proveniência. A investigação não comprovou que escalações, desfalques ou odds estejam hoje prontos para esse treino e não atribui a eles um ganho numérico inventado.

## Critério para aceitar a meta

Manter como objetivo 70% sobre todos os jogos anunciados, com três classes, cobertura explícita e contagem de empates. Em 153 jogos, isso exigiria pelo menos 108 acertos; o maior representante desta investigação teve 84. O salto restante é de 24 acertos nesse tamanho de amostra, não um simples arredondamento ou mudança visual nas porcentagens.

A próxima avaliação deve ter método e parâmetros registrados antes de resultados futuros, com relatório por classe, acurácia global, Brier, log-loss, tamanho da amostra e incerteza. Atingir 70% retrospectivamente em um recorte pequeno não autoriza anunciá-lo como desempenho garantido. A investigação não encontrou evidência para essa garantia, nem prova de que seja matematicamente impossível obter tal resultado no futuro.

## Artefatos e verificações

- [Entrada congelada: 684 jogos](bundesliga-experimentos-entrada-2026-11-04.json).
- [Experimentos, parâmetros, probabilidades, seleção e matrizes de confusão](bundesliga-experimentos-modelos-2026-11-04.json).
- [Referência anterior: 630 avaliações do motor atual](bundesliga-probabilidades-2026-11-04.json).

Conferidos: 78 configurações com métricas de validação, 630 identificadores distintos, vetores de três probabilidades finitas e limitadas, contagens das matrizes de confusão e acertos de empate, além do hash da entrada. As probabilidades originais mantêm a pequena cauda truncada do motor; as alternativas são normalizadas. A cobertura das estatísticas históricas varia e a coleta continua fora do snapshot. Nenhum resultado ao vivo foi usado para melhorar artificialmente uma previsão anterior ao jogo.

Os cálculos experimentais foram executados de forma transitória. Não foram criados módulos de aplicação, alterados parâmetros em produção ou promovido qualquer candidato. O relatório prepara uma decisão de implementação posterior e preserva a instrução de não criar código nesta etapa.
