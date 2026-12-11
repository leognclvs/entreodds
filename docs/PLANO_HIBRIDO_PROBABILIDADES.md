# Plano: recomendar o híbrido para a tela de Probabilidades

> **DOCUMENTO DE PLANO. Nada foi implementado, nada foi alterado no motor, no banco nem na tela.** Data: 24/11/2026. Decisão de origem: `docs/DECISOES.md`, H10 (veredito global do lacrado = híbrido). Cada alteração de banco descrita aqui **depende de decisão do usuário**.

## 1. O que a evidência sustenta (e o que não)

**Híbrido (C4):** Elo para o 1X2; Poisson com médias da liga (casa e fora) para totais, Ambos Marcam e placar exato.

| Tipo (lacrado, n) | Brier 1X2 do Elo | RPS do Elo | Brier "igual" (1/3) | Leitura |
|---|---|---|---|---|
| Liga (787) | 0,6208 | 0,2201 | 0,6667 | Elo melhor que "igual" com evidência (Δ Brier −0,0459 ✔) |
| Misto (141) | 0,6109 | 0,2279 | 0,6667 | Melhor que "igual" (Δ −0,0558 ✔) |
| Copa (145) | 0,6386 | 0,2507 | 0,6667 | **Sem evidência** de ser melhor que "igual" (Δ −0,0281, IC cobre 0) |

**O que o híbrido NÃO faz:** **Over 2,5, Ambos Marcam, placar e totais por time vêm de médias da competição.** Em cada data, **todos os jogos de uma mesma competição recebem a mesma probabilidade** nesses mercados (as médias evoluem devagar com os jogos já ocorridos). No lacrado, o Brier do Poisson-liga em Over 2,5 nas ligas foi 0,2489, **praticamente igual ao de dizer 50% sempre (0,2500)**: Δ "igual" − Poisson-liga = +0,0011 [−0,0034; +0,0053]. Em desenvolvimento ele foi um pouco melhor que o "igual" (0,2426 contra 0,2500), mas isso não se repetiu no lacrado. **O valor desses mercados no híbrido é informar o nível de gols da competição, não distinguir times.**

**Qualidade medida do híbrido (calibração, ECE; menor é melhor)** (`resultados/etapa_c/qualidade_hibrido_por_tipo.csv`):

| Conjunto | Tipo | n | ECE Elo casa / empate / fora | ECE Poisson-liga Over 2,5 / Ambos Marcam |
|---|---|---|---|---|
| Desenvolvimento | Liga | 2.724 | 0,014 / 0,021 / 0,024 | 0,024 / 0,030 |
| Desenvolvimento | Misto | 1.395 | 0,027 / 0,031 / 0,038 | 0,055 / 0,022 |
| Desenvolvimento | Copa | 734 | 0,035 / 0,043 / 0,064 | 0,026 / 0,085 |
| Lacrado | Liga | 787 | 0,043 / 0,028 / 0,032 | 0,026 / 0,031 |
| Lacrado | Misto | 141 | 0,074 / 0,056 / 0,077 | 0,064 / 0,096 |
| Lacrado | Copa | 145 | 0,084 / 0,046 / 0,093 | 0,051 / 0,151 |

O ECE de amostras pequenas (misto e copa no lacrado) é **ruidoso** e tende a ser maior só por isso; ele sinaliza prudência, não um defeito comprovado.

**O que o lacrado não sustentou (não entra neste plano como promessa):** a v1 no 1X2 (empate com o Elo), a v1 no Over 2,5 (sumiu) e o mando por competição em copas (pior que o Elo). **Só o placar exato da v1 se confirmou** (−0,0443 ✔), e ele aparece abaixo como hipótese.

## 2. Como o híbrido seria implementado (leitura do banco, sem escrita)

**Princípio: calcular sob demanda a partir de `catalog.Match` (somente `SELECT`), sem tabela nova, sem migration e sem gravar estado.**

1. **Elo (1X2).** Rodar a rotina de `experimentos/baselines_b.elo_probabilidades` sobre as partidas encerradas do banco, em ordem de data, com a chave de time = `Team.id` (e o nome só se faltar o id). Hiperparâmetros (K ∈ {10, 20, 30}, mando ∈ {40, 70, 100}) **escolhidos online pelo log loss do 1X2** com atraso de 1 dia, como no backtest; empate = taxa da competição × 4E(1−E). A previsão de um jogo futuro usa os ratings **atuais** (depois do último jogo encerrado).
2. **Poisson-liga (totais, Ambos Marcam, placar).** `baselines_b.poisson_liga`: λ_casa e λ_fora = média de gols de mandante e visitante da **competição** (todas as temporadas anteriores), com shrinkage de 10 jogos para a média global; matriz de placares 0..10 gols **normalizada**; mercados lidos da matriz.
3. **Cache.** O cálculo inteiro (≈ 8 mil partidas hoje) leva da ordem de segundos; deve ser feito **fora do request** e guardado no cache do Django (como `PREDICTION_CACHE_SECONDS` já faz no caminho Sofascore), com chave = identificador do modelo + data/hora do último jogo encerrado. **Sem escrita no Neon.**
4. **Pontos de integração (a adaptar sem quebrar quem já consome):** `predictions.services.gerar_previsao_partida` (usado por `MatchPredictionView`, por **Bolões** e por `sofascore.match_predictions`), `sofascore.services.gerar_previsao_sofascore` e a resposta de `MatchPredictionView`/`CatalogFixturePredictionView`. O híbrido deve devolver **a mesma estrutura** (`home_team`, `away_team`, `matches_used`, `lambda_*`, `markets`, …) com campos **aditivos** novos (seção 7). **`fair_odd` continua existindo** (Bolões o usa); nada de odds de casas.
5. **Jogo em andamento (`inplay.py`):** o condicionamento por placar e minuto usa o λ da previsão pré-jogo. Com o híbrido o λ seria o da competição (sem times), então **o ao vivo permanece no motor atual (v0) até haver validação própria**. Isso fica declarado.
6. **Dados necessários:** só gols, datas, times e competição (colunas que existem para todas as competições do banco). Sem xG, escanteios ou cartões.

## 3. Convivência com o v0: versionamento, flag, rollback e lado a lado

| Necessidade | Proposta | Escrita no banco? |
|---|---|---|
| **Identificar o modelo** de cada previsão | Campo `model: {id: "hibrido-1", version: 1, label, validado_em}` na resposta (aditivo). O v0 passa a declarar `model.id = "v0"`. | Não |
| **`ModelVersion`** | Hoje ele é um **snapshot imutável de `PredictionSettings`** criado a cada PATCH do admin (`version` inteiro único, `settings` JSON, `label`). Poderia guardar um registro "hibrido-1" com a configuração (grade do Elo, pseudo-jogos), **mas isso é uma escrita**. | **Sim (1 linha)**. **Decisão sua**; alternativa: manter o registro de versões em arquivo versionado no repositório. |
| **Flag liga/desliga** | Preferência: variável de ambiente/configuração Django `PREDICTION_ENGINE` (`v0`, `hibrido`, `ambos`), lida no deploy. Alternativa: `accounts.SiteFlag` (flag booleana pública que **já existe**, `key`/`value`), que exige **gravar uma linha**. | Env var: **não**. `SiteFlag`: **sim** (1 linha). |
| **Rollback** | Voltar `PREDICTION_ENGINE=v0` (um reinício) restaura o comportamento atual, porque o v0 **não é alterado nem removido**. O cache usa o id do modelo na chave, então não há mistura. | Não |
| **Comparação lado a lado antes de trocar** | Modo `ambos`: o endpoint devolve o v0 como principal **e** o híbrido num campo `alternativa` (ou o parâmetro `?engine=hibrido` para staff), e a tela de admin mostra as duas colunas (1X2, Over 2,5, Ambos Marcam, placar) para os mesmos jogos. Nada muda para o público. | Não |
| **Reprodutibilidade** | Os hiperparâmetros do híbrido ficam em arquivo versionado (`regras`/config), e a semente e o código do backtest permanecem no repositório. | Não |

## 4. Cobertura dos 31 mercados atuais

| Grupo | Mercados (id do motor) | Fonte no híbrido | Estado proposto |
|---|---|---|---|
| **1X2 e derivados do 1X2** (3) | `1x2`, `chance-dupla`, `draw-no-bet` | **Elo** (chance dupla e "empate anula" são funções do 1X2) | **Cobertos**, validados no lacrado |
| **Nível da competição** (4) | `over-under-total` (linhas 0,5 a 5,5), `btts`, `goal-range`, `exact-score` | **Matriz do Poisson-liga** | **Cobertos, com aviso de produto** (seção 5). Placar exato: melhor que a frequência (log loss), mas **hipótese v1** (seção 5.1) |
| **Por time, derivados da matriz** (5) | `home-team-total`, `away-team-total`, `clean-sheet`, `team-score-2plus`, `team-score-3plus` | Matriz do Poisson-liga | **Marcados "nível da competição, sem distinção de times"**: com λ iguais para casa e visitante da competição, quase não carregam informação do jogo. Sugestão: ocultar por padrão |
| **Handicap** (1) | `asian-handicap` | Matriz | **Desativado: "sem modelo validado".** Sem diferença de força entre times, o handicap só reflete o mando da competição |
| **Combinados** (2) | `result-over`, `result-btts` | Exigem a distribuição **conjunta** resultado × gols; o híbrido junta dois modelos separados e **não a tem** | **Desativados: "sem modelo validado"** (alternativa a testar: reponderar a matriz do Poisson-liga para casar com o 1X2 do Elo; é um modelo novo, não validado) |
| **Tempos** (5) | `first-half-1x2`, `second-half-1x2`, `first-half-ou`, `second-half-ou`, `first-goal` | Nenhuma fonte validada | **Desativados: "sem modelo validado"** |
| **Especiais** (11) | `corners-ou`, `team-corners`, `half-corners`, `cards-ou`, `team-cards`, `shots-ou`, `shots-on-target-ou`, `gk-saves-ou`, `big-saves-ou`, `fouls-ou`, `passes-ou` | Nenhuma | **Desativados: "sem modelo validado"**. **Escanteios e cartões dependem da etapa (d).** Medido (Etapa a): o v0 era pior que a frequência da liga em escanteios e cartões; finalizações, defesas, faltas e passes nunca foram validados |

Contagem: 3 + 4 + 5 + 1 + 2 + 5 + 11 = **31**. **Cobertos de fato: 7 (3 de 1X2 + 4 do nível da competição)**; os demais, marcados ou ocultos.

**Mudança de comportamento a decidir pelo usuário:** hoje a tela mostra todos os mercados do v0 como se fossem equivalentes. Com o híbrido, **a maior parte da lista some ou fica marcada**. Isso é intencional e honesto, mas muda a experiência.

## 5. Aviso honesto de produto

**Texto proposto para a tela (mercados de totais, Ambos Marcam e placar), em linguagem simples:**

> "**Estimativa do nível de gols da competição.** Esta probabilidade usa a média de gols da competição (em casa e fora). **Ela é a mesma para todos os jogos da competição e não distingue os times.** Não é garantia de resultado."

- Mostrar um selo **"nível da competição"** nesses mercados e **não** destacá-los como "previsão do jogo".
- Mostrar o **1X2** com o selo **"estimativa baseada na força relativa dos times (Elo)"**.
- Evitar rankings de "melhor aposta"; a tela já é sem dinheiro e sem odds.

### 5.1 Alternativa: v1 só no placar exato (HIPÓTESE a testar, nunca decisão agora)
- **Único ganho confirmado da v1:** log loss do placar exato −0,0443 [−0,0604; −0,0284] ✔ nas ligas (e −0,0558 ✔ em desenvolvimento).
- **Hipótese:** usar a matriz de placares da v1 apenas nos mercados de placar (`exact-score`, `goal-range`).
- **Riscos honestos:** (i) se a mesma matriz derivar também `over-under-total` e `btts`, os totais passam a vir da v1 (no lacrado, nem melhor nem pior que o Poisson-liga: Δ −0,0002); (ii) se os totais continuarem do Poisson-liga e o placar da v1, **os mercados ficam incoerentes entre si** (a soma das probabilidades de placar não bate com Over 2,5); (iii) a v1 exige o código e os dados de treino em produção.
- **Como testar:** em um **novo lacrado** (jogos posteriores a 2026-11-22) com a hipótese, o candidato e a regra declarados **antes**. **Não fazer agora.**

## 6. Flags de confiança e qualidade medida exibidas junto às probabilidades

**Campos novos (aditivos) na resposta:**
- `model` (id, versão);
- `confianca`: `n_jogos_casa`, `n_jogos_fora`, `baixa_confianca` (algum time < 4 jogos), `sem_historico` (algum time com 0 jogos), conforme R4 (contagem de jogos anteriores do time em qualquer competição do banco);
- `qualidade`: por mercado/tipo, **Brier e RPS (1X2) e ECE**, com **n e período** (valores da seção 1, atualizados periodicamente) e o rótulo "validado em 2026-10-05..2026-11-22" ou "em desenvolvimento".

**Aviso nas copas (obrigatório na tela):** nas copas, **o híbrido não mostrou evidência de ser melhor que "igual" no 1X2 (n = 145)** e a v1 foi **pior** que o Elo. Em desenvolvimento, **metade das partidas de copa tem algum time sem histórico**. Proposta: nas copas exibir o 1X2 com o selo **"baixa confiança"** em todos os casos, ou ocultar o 1X2 quando `sem_historico` for verdadeiro (decisão do usuário).

## 7. Medir o acerto em produção: `PredictionLog` (sem criar migration)

**Necessidade.** Para saber se o híbrido acerta de verdade em produção, é preciso **registrar cada previsão feita antes do jogo e resolvê-la depois** (Brier por resultado, `PredictionLog.resolve`). Hoje o `PredictionLog` tem **0 registros** e **uma restrição única em `(match_id, market_id, outcome_label)`**, o que **impede guardar a mesma previsão de dois modelos** e, portanto, comparar v0 e híbrido lado a lado. Também guarda `predicted_prob`, `model_version` (inteiro, opcional, **fora** da chave) e campos de odds que não usamos.

| Opção | O que é | Prós | Contras |
|---|---|---|---|
| **A. Migration que inclua `model_version` na restrição única** | Altera a constraint no banco | Solução limpa; compara qualquer número de modelos | **Migration no banco compartilhado com o EntreOdds**; precisa de proposta escrita e aprovação |
| **B. Branch do Neon** (opção que você já indicou) | Aplicar a migration e o registro no **branch**, não no banco principal | Seguro; permite testar sem afetar o EntreOdds | Custo/organização; é preciso decidir depois como promover |
| **C. Sem migration: codificar o modelo no `market_id`** (ex.: `hibrido-1:1x2`) | Usa o campo existente; a restrição única deixa de colidir | Nenhuma migration | **Gambiarra**: mistura significado no `market_id`; relatórios precisam desfazer o prefixo; **ainda escreve linhas no banco** |
| **D. Arquivos locais/versionados** | Registrar previsões em arquivo (CSV/Parquet) fora do banco | Zero escrita no Neon | Não alimenta a tela nem o admin; mais trabalho para integrar |

**Recomendação (a decidir por você):** **B + A** (migration só no branch, validada, depois promovida com aprovação). **Nada será criado até a sua decisão.** Qualquer uma das opções A, B (no branch) e C **escreve no banco**; só **D** não escreve.

## 8. Testes de paridade e plano de ativação gradual

**Testes (a escrever antes da ativação):**
1. **Paridade offline × produção:** o cálculo de produção do Elo e do Poisson-liga devolve **exatamente** (diferença < 1e-9) as probabilidades de `experimentos/baselines_b.py` em jogos sorteados (mesmo critério de paridade já usado no v0).
2. **Sem vazamento:** a previsão de um jogo não muda se os resultados de jogos **iguais ou posteriores** a ele mudarem (teste de mutação do futuro).
3. **Coerência:** 1X2 soma 1; chance dupla e "empate anula" batem com o 1X2; a matriz de placares soma 1; Over/Under complementares.
4. **Contrato da API:** os campos atuais **continuam iguais** quando `PREDICTION_ENGINE=v0`; os campos novos são só aditivos; o frontend atual (`tsc -b` e `vite build`) **não quebra**.
5. **Regressão de Bolões e Sofascore:** os consumidores de `gerar_previsao_partida` seguem funcionando com o v0 e com o híbrido.
6. **Cache e rollback:** trocar o motor invalida o cache (chave com `model.id`); voltar ao v0 restaura as respostas antigas.
7. **Desempenho:** o cálculo fora do request, com orçamento de tempo e de memória; falha graciosa (cai para o v0).

**Ativação gradual (cada degrau exige a sua autorização):**
1. **Sombra:** os dois rodam; o público vê o v0; o híbrido é calculado e (se você aprovar a opção de log) registrado; nenhuma mudança visível.
2. **Admin:** painel lado a lado com 1X2, Over 2,5, Ambos Marcam e placar dos dois modelos para os mesmos jogos.
3. **Visível, opcional:** o híbrido aparece como "nova estimativa" ao lado do v0, com os avisos da seção 5 e 6.
4. **Principal por tipo:** liga primeiro (onde há evidência), depois misto; **copa só com os avisos e depois de nova evidência**.
5. **Critério de avanço:** a qualidade em produção (Brier/RPS e ECE medidos no log) **não pior que a esperada** (seção 1) e sem incidentes; **parar** e voltar ao v0 se um alarme disparar (por exemplo Brier do 1X2 pior que "igual" em uma janela de 30 dias).

## 9. Riscos e decisões pendentes (decididas em 24/11/2026: ver seção 10)

- **Riscos:** (i) a tela perde a maior parte dos mercados (mudança de produto); (ii) usuários podem ler o Over 2,5 do híbrido como previsão do jogo (mitigado pelo aviso); (iii) o Elo depende da qualidade de identificação de times (há nomes divergentes e um time duplicado; a chave usa `Team.id`); (iv) as copas têm pouca evidência e metade sem histórico; (v) o desempenho do cálculo sob demanda precisa de cache.
- **Decisões que são suas:** a) opção para o `PredictionLog` (seção 7); b) flag por variável de ambiente ou `SiteFlag` (seção 3); c) `ModelVersion` no banco ou arquivo (seção 3); d) o que fazer com os mercados desativados e com o 1X2 em copas (seções 4 e 6); e) se a hipótese da v1 no placar exato vira um novo lacrado.

## 10. Decisões do usuário (24/11/2026) e impacto sobre Bolões e Sofascore

### 10.1 Decisões registradas (nada disto está implementado)
1. **`PredictionLog`: opção D** (arquivos locais versionados), **sem escrita no banco**. B + A (migration em branch do Neon) fica **adiada** para se/quando o híbrido for aberto ao público.
2. **Flag:** variável de ambiente `PREDICTION_ENGINE` (`v0`, `hibrido`, `ambos`); **sem `SiteFlag`**. **`ModelVersion`:** registro em **arquivo versionado no repositório**, sem escrita no banco. Ambos voltam a ser discutidos junto com B + A se o híbrido for ativado ao público.
3. **Tela:** por padrão **ocultar** os mercados "sem modelo validado" e os 5 "por time" (a lista fica menor, de propósito). **Copas:** 1X2 **sempre** com o selo de baixa confiança; quando `sem_historico` for verdadeiro, **não mostrar a probabilidade**, apenas "sem histórico suficiente para estimar" (um número calculado sobre o rating inicial seria falsa precisão). Mantidos o texto do aviso de produto (nível da competição) e o selo do 1X2 (Elo).
4. **Antes de qualquer mudança real: confirmar o impacto sobre Bolões e Sofascore** (abaixo) e avisar o usuário.

### 10.2 Quem consome `gerar_previsao_partida` (levantamento por leitura de código)
| Consumidor | Onde | O que usa |
|---|---|---|
| **Bolões** | `apps/boloes/services.py::pull_matches_into_bolao` (só jogos "legados") | `previsao.markets` dos mercados `1x2`, `btts`, `over-under-total` (linha 2.5), **`corners-ou` (9.5)** e **`cards-ou` (3.5)**; grava `odds = max(1,01, fair_odd)` e `fair_probability` em `BolaoMatchOdds`. Se a previsão é `None`, a partida vai para `sem_previsao` e é pulada. |
| **Sofascore** | `apps/sofascore/match_predictions.py::prediction_for_match` (+ `services.gerar_previsao_sofascore`, cache de 600 s por `previsao:{home_id}:{away_id}`) | Pré-jogo: `serialize_prediction(base)`. Ao vivo: `inplay.condition_prediction(base, ...)`, que usa `lambda_home`/`lambda_away`, `markets`, `matches_used`, `home_strength`/`away_strength`. |

### 10.3 Impacto (hoje e com o híbrido)
- **Hoje, com `PREDICTION_ENGINE=v0` (ou sem a variável): NADA muda** para Bolões e Sofascore. O v0 não é alterado nem removido.
- **Se o híbrido virasse o motor de `gerar_previsao_partida` (o que NÃO está proposto), Bolões seria afetado em três pontos:**
  1. **Escanteios e cartões:** `_outcomes_do_mercado` devolve lista vazia para mercado ausente. Com os mercados `corners-ou` e `cards-ou` ocultados, **cada partida puxada ficaria com 3 dos 5 mercados**, **sem erro e sem aviso**. É a mudança mais perigosa porque é silenciosa. Depende da etapa (d).
  2. **`over-under-total` 2.5 e `btts`** passariam a ser **iguais para todos os jogos da competição** (as `fair_odd`s do bolão deixariam de distinguir os times).
  3. **`sem_previsao`** mudaria de critério: o híbrido cobre qualquer jogo com times identificáveis (menos jogos pulados), mas as copas ficariam com a regra "sem histórico → sem número" (mais jogos pulados nas copas).
- **Sofascore:** o ao vivo usa o λ pré-jogo **por time**; o híbrido não tem λ por time, então o plano **mantém o ao vivo no v0**. No pré-jogo, o contrato de resposta deve permanecer idêntico (campos novos só aditivos) e a chave do cache deve incluir o `model.id`, para não misturar respostas.
- **Princípio que protege os dois:** o híbrido entra por um **ponto de entrada novo e separado** (`gerar_previsao_hibrida`, escolhido pela tela de Probabilidades conforme `PREDICTION_ENGINE`), **sem trocar `gerar_previsao_partida`**. Bolões e Sofascore continuam chamando o v0 até haver autorização expressa para migrá-los, e a regressão (seção 8, item 5) roda antes.
- **`fair_odd`, Handicap Asiático e `odds_at_prediction` não são tocados.**


## 11. Atualização (24/11/2026, após a etapa (d)): escanteios e cartões amarelos como "nível da competição"

**Decisão do usuário:** o híbrido passa a cobrir **`corners-ou`** e **`cards-ou`** (cartões **amarelos**) com a **média da liga em binomial negativa (B1)**, com o selo **"nível da competição"** e o aviso da seção 5. **Esta seção substitui, para esses dois mercados, a linha "Especiais" da seção 4 e o item 1 de 10.3** (o Bolão deixa de perder esses dois mercados). **Os mercados por time (`team-corners`, `team-cards`) e `half-corners` continuam "sem modelo validado" e ocultos.** Vermelhos estão fora. Desenvolvimento, sem confirmação (`docs/DECISOES.md`, H13 e H14).

### 11.1 O que a evidência diz, com números (n de teste: escanteios 4.424; cartões amarelos 5.196)
| Mercado (linha do Bolão) | Brier do B1 | Brier de "50% sempre" | Brier da frequência | Taxa-base observada | ECE do B1 |
|---|---|---|---|---|---|
| Escanteios, Over 9,5 | **0,2463** | 0,2500 | 0,2475 | 53,9% | 0,0064 |
| Cartões amarelos, Over 3,5 | **0,2190** | 0,2500 | 0,2200 | 65,5% | 0,0118 |

- **O B1 é melhor que a frequência** (Brier do Over 9,5 −0,0011 ✔; do Over 3,5 −0,0010 ✔; log score do total: escanteios +0,0874 a favor do B1, cartões +0,0473) e **bem calibrado**.
- **Mas o Brier fica perto da taxa-base:** em escanteios 0,2463 contra 0,2500 de "50% sempre" (ganho de 0,0037); em cartões 0,2190 reflete sobretudo o desequilíbrio da taxa-base (65,5%), não distinção entre jogos. **A informação é o nível esperado da competição; não distingue os jogos.** Isto é o mesmo estatuto dos totais de gols (seção 5).
- **Não há tendência de time nem de árbitro para escanteios** (efeitos ≈ ±3%). Em cartões o modelo completo (L3) é uma **hipótese** com ganho pequeno (−0,0090 de log score), **não adotada**.
- **Aviso na tela (texto proposto):** "**Estimativa do nível de escanteios (ou de cartões amarelos) da competição.** Usa a média da competição; **é a mesma para todos os jogos dela e não distingue os times nem o árbitro.** Não é garantia de resultado."

### 11.2 Efeito no Bolão (que usa `fair_odd` e `fair_probability`) — apresentado, sem decidir
O Bolão grava `odds = max(1,01, fair_odd)` e `fair_probability` por partida (`pull_matches_into_bolao`). **Se a probabilidade é a mesma para todos os jogos de uma competição, a `fair_odd` também é**, e a pontuação (ficha × odd) **perde o poder de diferenciar palpites entre jogos**: acertar "Over 3,5 cartões" paga o mesmo em um jogo de times disciplinados e em um de times violentos, e o prêmio por "zebra" desaparece nesses mercados. Hoje, com o v0, as odds variam por jogo, **mas o v0 era pior que a frequência** (Brier 0,2698 contra 0,2468 em escanteios; 0,2325 contra 0,2249 em cartões; Etapa a, universo diferente): variam sem fundamento medido. Já `over-under-total` (2,5) e `btts` do híbrido **também** seriam constantes por competição (seção 10.3); só o **1X2 (Elo)** distingue jogos.

Ilustração (taxas-base): Over 3,5 amarelos ≈ 65,5% ⇒ odd justa ≈ 1,53 (Over) e ≈ 2,90 (Under) em **todos** os jogos da competição; Over 9,5 escanteios ≈ 53,9% ⇒ ≈ 1,86 e ≈ 2,17.

| Opção | O que acontece no Bolão | Prós | Contras |
|---|---|---|---|
| **1. Manter os 5 mercados com odds constantes por competição** (selo "odd fixa da competição") | Os palpites seguem funcionando; só o 1X2 tem odd por jogo | Nenhuma perda de mercados; honesto se o selo aparecer | Pontuação sem prêmio por zebra nos 4 mercados constantes; ranking mais dependente de acertar o 1X2 |
| **2. Bolão só com o 1X2** (e demais mercados ocultos) | Odds sempre distintas por jogo | Pontuação coerente com o que o modelo distingue | Bolão perde 4 de 5 mercados (muda o produto) |
| **3. Manter o v0 no Bolão** (ponto de entrada separado, seção 10.3) | Nada muda para o Bolão | Zero risco de regressão | Odds com variação **sem fundamento medido** (pior que a frequência) |
| **4. Odds constantes com pontuação fixa por mercado** (em vez de ficha × odd) | Cada acerto vale um valor fixo por mercado | Transparente | Mudança de regra do jogo; mexe no `fair_odd`/regras do Bolão (**fora do escopo sem autorização**) |

**Não decidido.** Qualquer mudança no Bolão exige autorização expressa, o aviso de impacto da seção 10 e a regressão do item 5 da seção 8.
