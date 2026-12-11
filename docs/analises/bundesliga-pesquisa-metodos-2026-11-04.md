# Pesquisa de métodos para melhorar o acerto 1X2 da Bundesliga

Pesquisa em 04/11/2026. Objetivo: melhorar a escolha única entre vitória do mandante, empate e vitória do visitante, conservando todos os jogos no denominador. A meta de 70% permanece um objetivo; nenhuma fonte consultada comprova que ela será alcançada no EntreOdds. Esta etapa realizou pesquisa e inspeção do código, sem implementar modelos ou alterar previsões congeladas.

## Recomendação

Minha prioridade é comparar **pi-ratings com um classificador supervisionado de três classes**, usando CatBoost ou outro gradient boosting e uma regressão multinomial como controle. É uma inferência para este projeto, apoiada nos trabalhos abaixo; não um resultado já medido aqui. A rodada anterior explorou fórmulas Poisson/Elo e reponderações, mas ainda não testou essa combinação de novas representações de força com árvores supervisionadas.

Antes disso, há parâmetros do fluxo atual que precisam de conferência funcional. Corrigir a coerência desses parâmetros melhora a validade do próximo experimento; não se atribui à correção um ganho de acerto inexistente.

## Evidências e aplicação

| Prioridade | Candidato | Base encontrada | Aplicação proposta e limite |
|---|---|---|---|
| 1 | pi-ratings + gradient boosting | O estudo de Hubáček, Šourek e Železný usou ratings e atributos do futebol com árvores; Yeung e colaboradores examinaram CatBoost com pi-ratings. | Aprender relações entre mando, forças e forma. Incluir empate como classe. É um candidato, não garantia de superar Poisson nesta liga. |
| 2 | Histórico contínuo e características melhores | Berrar e colaboradores avaliaram representações temporais que atravessam temporadas e diferentes algoritmos. | Testar janelas curtas e longas por equipe, força dos adversários e diferenças casa/fora, escolhidas em validação temporal. Não adotar um tamanho de janela como número universal. |
| 3 | Modelo probabilístico de placares com dependência | A documentação oficial footBayes reúne Poisson bivariado, Dixon–Coles, modelos dinâmicos e alternativas. | Comparar uma estimação adequada de dependência e empates com o Poisson independente e a correção simplificada já testada. Verificar 0–0, 1–1 e 2–2; não inflar todos os empates indiscriminadamente. |
| 4 | Odds como referência e possível entrada | Hegarty e Whelan estudaram informação em mercados 1X2 e handicap; Football-Data publica histórico alemão. | Primeiro medir o favorito do mercado nos mesmos jogos. Depois comparar modelo sem odds, odds isoladas e combinação aprendida. Manter a saída 1X2 e um horário de antecedência comum. |
| 5 | Força dos jogadores e escalação disponível antes do jogo | Wolf e colaboradores construíram ratings individuais a partir de partidas e escalações. | Testar mudança da força do onze inicial em relação à equipe habitual. O estudo não valida nossa meta de 70% com empates; a disponibilidade anterior ao jogo precisa ser comprovada. |
| 6 | Produção e qualidade de chances | Mendes-Neves e colaboradores propõem prever quantidade e qualidade dos chutes e simular gols. | Comparar com médias de xG: a mesma média pode esconder distribuições de chances diferentes. O resultado probabilístico publicado não deve ser convertido em percentual de acerto. |

### Fontes primárias e interpretação

**Árvores e ratings.** [Hubáček, Šourek e Železný, Learning to predict soccer results from relational data with gradient boosted trees](https://link.springer.com/article/10.1007/s10994-018-5704-6) relata o uso de pi-ratings, PageRank e atributos construídos para previsão de jogos futuros. Isso fundamenta testar representações e relações que não cabem numa soma fixa de pesos. A evidência não determina qual biblioteca vencerá na Bundesliga.

[Yeung e colaboradores, 2024](https://link.springer.com/article/10.1007/s10994-024-06608-w) usaram CatBoost com pi-ratings, cinco anos de dados e três conjuntos de treino/validação. O artigo informa posição 16 no desafio de 2023 e RPS 0,2195. Esse resultado também mostra o limite da recomendação: boa validação não garante liderança num teste posterior. RPS não é porcentagem de acertos; não se calcula acurácia como 1 − RPS. O resumo e a versão arXiv foram consultados, sem afirmar acesso integral ao texto pago.

**Representação e janela.** [Berrar, Lopes e Dubitzky, 2024](https://link.springer.com/article/10.1007/s10994-024-06625-9) estudam características construídas a partir das séries das equipes. A combinação de temporadas foi útil nos experimentos, e métodos simples também tiveram bom desempenho. No estudo, o melhor alcance de histórico variou entre ligas. Para o EntreOdds, isso sugere testar a representação antes de aumentar a complexidade do algoritmo; a escolha da janela deve ser refeita por validação temporal.

**Dependência dos placares.** O [guia oficial do footBayes](https://cran.r-project.org/web/packages/footBayes/vignettes/footBayes_a_rapid_guide.html), consultado na versão datada de 06/10/2026, descreve alternativas estáticas e dinâmicas, incluindo Poisson bivariado e Dixon–Coles. É uma referência de formulação e comparação, não um benchmark numérico contra nossos dados. A aproximação usada na pesquisa anterior não equivale à estimação integral desses modelos.

**Mercado.** [Hegarty e Whelan, versão dos autores de junho de 2024](https://www.karlwhelan.com/Papers/IJF.pdf), publicada posteriormente no International Journal of Forecasting, examina informação nas odds 1X2 e de handicap. Usar essas informações como variáveis não altera a definição do nosso acerto: o resultado final continua sendo uma das três classes. Não se confunde previsão com retorno financeiro.

**Escalações.** [Wolf, Schmitt e Schuller, A football player rating system](https://journals.sagepub.com/doi/10.3233/JSA-200411) estima forças individuais e relaciona a composição das equipes às previsões. A avaliação citada considera o time favorecido e pode errar quando ocorre empate; portanto, não oferece comprovação direta de desempenho na tarefa completa pretendida. A aplicação local exige apenas a escalação conhecida no instante da previsão, sem substituições ou minutos jogados do próprio jogo como entrada.

**Chances.** [Mendes-Neves e colaboradores, preprint de 2025](https://arxiv.org/html/2501.05873v1) propõe estimar distribuições de quantidade e qualidade de chutes. O trabalho fornece uma formulação diferente de simplesmente misturar gols e xG; seus resultados e sua avaliação de retorno não comprovam 70% de acurácia 1X2.

## Fonte concreta para ampliar a base

A página [Germany Football Results and Betting Odds](https://football-data.co.uk/germanym.php) lista arquivos CSV de várias temporadas de Bundesliga 1 e 2, com resultados, estatísticas e odds. Ela pode servir para ampliar o histórico e investigar a força de equipes promovidas. Nesta etapa, a estrutura dos arquivos e a documentação foram verificadas; não houve importação nem conciliação com o catálogo.

As [notas do fornecedor](https://football-data.co.uk/notes.txt) distinguem os campos de odds anteriores ao fechamento daqueles de fechamento, identificados por C. Isso não fornece, por si só, um timestamp exato e uniforme de observação para cada preço. Um modelo de previsão 24 horas antes não pode usar como entrada uma odd coletada perto do início. A alternativa é comparar no horário comum disponível ou coletar snapshots próprios daqui em diante. Estatísticas finais da linha do jogo-alvo não são entradas anteriores ao jogo; apenas seu histórico defasado pode alimentar o treino.

## Inspeção local: parâmetros que podem enganar o ajuste

As observações abaixo se referem ao fluxo catalogado de apps/predictions/services.py, collector.py e engine.py consultado nesta pesquisa, não a todos os endpoints ou modelos do sistema.

| Observação no código | Consequência | Teste necessário |
|---|---|---|
| collect_team_stats recebe decay_factor padrão 0,90 e o serviço não repassa a configuração. O motor normaliza o total ponderado com o decay_factor configurado. | Mudar esse parâmetro pode tornar numerador e denominador inconsistentes. Se a configuração é 0,90, essa divergência específica não ocorre. | Variar o parâmetro em exemplos controlados e verificar agregação e normalização juntas. Depois medir desempenho fora do ajuste. |
| matches_count existe nas configurações, mas não é aplicado ao histórico selecionado nesse serviço. | Mudar a janela no cadastro não necessariamente muda os jogos usados. | Conferir os identificadores efetivamente usados com janelas 5/10/20/40; criar um controle explícito de janela integral. |
| weight_head_to_head é passado e normalizado, mas não há uso posterior desse peso no fluxo consultado para alterar os lambdas. | Um ajuste desse controle pode não produzir efeito na previsão principal. | Comparar as saídas ao variar apenas o peso; verificar se a funcionalidade deve ser conectada ou retirada do ajuste desse fluxo. Não se presume que confronto direto trará ganho. |
| home_advantage_mode e competition_home_advantages não são aplicados por esse serviço, que usa o fator global. | Configurar um fator específico da Bundesliga pode não alterar esta previsão. | Conferir a configuração efetivamente escolhida em cada competição e comparar um fator estimado no treino. |

Esses pontos foram encontrados por leitura do código. Não foram corrigidos nesta etapa e não se afirma que expliquem sozinhos a taxa observada. Nos testes experimentais próprios, janelas e decaimentos foram aplicados explicitamente; os resultados experimentais não passam a ser os da produção por terem sido documentados.

## Próximo experimento que considero mais útil

1. Preservar os arquivos e as previsões futuras já congeladas. Não substituí-los por um modelo escolhido depois de ver os resultados.
2. Fixar a tarefa e o momento: prever 1X2 para todos os jogos, com uma antecedência definida. Se houver uma versão após escalações, avaliá-la separadamente da versão anterior.
3. Conciliar histórico adicional com identificadores estáveis, datas e participantes. Reservar um período posterior antes de escolher variáveis e parâmetros.
4. Comparar poucos candidatos: referência atual; multinomial com pi-ratings; gradient boosting com os mesmos atributos; melhor modelo probabilístico de placares como controle.
5. Adicionar grupos de informação separadamente: histórico de gols; xG/chutes anteriores; descanso e calendário completo; força do elenco; odds no mesmo horário. Cada adição só merece permanecer se mostrar ganho fora do treino.
6. Medir acerto global, precisão e recuperação de empates, Brier e log-loss com cobertura integral. Comparar também todos os modelos com a referência de mercado. Escolher limiares somente na validação.
7. Repetir em blocos temporais posteriores e verificar estabilidade. Os nove jogos futuros já congelados são um início de acompanhamento, não uma amostra suficiente para confirmar a meta.

Treino com partidas de outras ligas pode ser um experimento adicional se os indicadores forem comparáveis, com identidade da liga e diferenças de calendário explícitas. Essa é uma proposta, não um ganho demonstrado no EntreOdds. Com apenas 990 resultados no snapshot local, ampliar muito a complexidade sem ampliar e validar a informação corre o risco de ajustar ruído.

## Decisão sugerida

Começar por coerência dos parâmetros, histórico conciliado e pi-ratings + classificador de três classes. Usar odds como referência separada e, havendo dados confiáveis no mesmo horário, como possível entrada adicional. Modelos mais complexos de placares e escalação entram depois como comparações com ganho incremental medido. Não há fundamento para prometer um salto fixo para 60%, 65% ou 70% antes de executar os testes.

Esta pesquisa não repetiu os experimentos anteriores, não configurou acompanhamento automático, não alterou banco ou código e não mudou os nove prognósticos futuros. Os resultados já medidos continuam no [relatório da segunda rodada](bundesliga-rodada2-testes-2026-11-04.md).
