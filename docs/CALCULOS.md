# Cálculos do motor de previsão, explicados para quem não é de estatística

> Estado: **Etapa (a)** — descreve o motor atual (**v0**) com um exemplo real passo a passo. As seções das versões corrigida (v0-corrigida) e unificada (v1) serão acrescentadas nas próximas etapas. Todas as fórmulas citam o arquivo e a função de origem (`backend-eo/apps/predictions/engine.py`, salvo indicação).

## 1. A ideia geral em uma frase

O motor estima **quantos gols cada time deve marcar** naquele jogo (os "gols esperados", chamados λ) e, a partir deles, calcula a chance de cada placar. Todas as probabilidades (vitória, Over/Under, Ambos Marcam…) saem somando fatias dessa tabela de placares.

## 2. Passo a passo (v0)

### Passo 1 — Quais jogos entram (`predictions/services.py`, `gerar_previsao_partida`)
Todos os jogos **já encerrados antes** do jogo a prever, **da mesma competição e temporada**. Cada time precisa ter pelo menos **2** jogos (número escolhido pelo código original, sem evidência de que seja suficiente). Sem isso, não há previsão.

### Passo 2 — Resumo de cada time (`predictions/collector.py`, `collect_team_stats`)
Soma gols, xG, finalizações, escanteios, cartões, posse etc. de todos os jogos do time. Calcula também a **forma** (V/E/D dos 5 últimos) e um **xG ponderado** em que o jogo mais recente pesa 1, o anterior 0,9, o anterior 0,81 e assim por diante (`peso = 0,9^i`).

### Passo 3 — Força de ataque (`calculate_team_strength`)
Compara o time com a **média da liga** (valor 1,0 = igual à média; 1,3 = 30% acima). A força de ataque é uma média ponderada de seis comparações:

```
ataque = 35,3% · (xG ponderado por jogo ÷ média de xG por time da liga)
       + 29,4% · (gols por jogo ÷ média de gols por time da liga)
       +  2,4% · (finalizações por jogo ÷ média da liga)
       + 17,6% · (pontos por jogo nos 5 últimos ÷ 2)
       + 11,8% · (média de gols e xG nos jogos em casa/fora ÷ média da liga)
       +  3,5% · (posse média ÷ 50)
ataque final = ataque × (0,8 + 0,5 × conversão de grandes chances)
```

Os pesos vêm do banco (xG 30, gols 25, forma 15, mando 10, posse 3, finalizações 2; soma 85) e são normalizados para somar 100% (`normalize_weights`), daí 35,3%, 29,4% etc. **Atenção:** duas dessas comparações **não valem 1,0 para um time médio** (a da forma, ≈ 0,69, e o multiplicador de eficiência, ≈ 0,80). Isso derruba o ataque de um time médio para ≈ 0,76. É o achado B2 da auditoria; a decomposição numérica está em `experimentos/resultados/etapa_a/decomposicao_ataque.md`.

### Passo 4 — Força de defesa
```
fator = média de gols (ou xG) sofridos pela liga ÷ gols (ou xG) sofridos pelo time   (máx. 3,0)
defesa = 5% · média dos fatores + 95% · 1,0
```
Como o peso da defesa é só **5%**, a defesa de todo mundo fica em ≈ 1,00 e o adversário quase não influencia a previsão (achado B3).

### Passo 5 — Gols esperados (`calculate_lambdas`)
```
λ_casa = ataque_casa × (1 ÷ defesa_visitante) × (média de gols da liga ÷ 2) × 1,25
λ_fora = ataque_fora × (1 ÷ defesa_casa)      × (média de gols da liga ÷ 2)
(cada λ limitado entre 0,2 e 5,0)
```
O 1,25 é o "fator de mando": o mandante ganha 25% de gols esperados. É um valor global do banco; não varia por liga.

### Passo 6 — Tabela de placares (`build_score_matrix`)
Assume que os gols de cada time seguem uma distribuição de Poisson independente:

```
P(time marca k gols) = e^(−λ) · λ^k / k!
P(placar h × a) = P(casa marca h) · P(fora marca a)        (h e a de 0 a 10)
```

Exemplo à mão: com λ = 1, P(0 gols) = e⁻¹ = 0,3679 e P(2 gols) = e⁻¹ · 1² / 2! = 0,1839.

### Passo 7 — Mercados (`generate_all_markets`)
- **1X2:** soma das células em que casa > fora, casa = fora, casa < fora.
- **Over 2,5:** soma das células em que h + a ≥ 3.
- **Ambos Marcam:** soma das células com h ≥ 1 e a ≥ 1.
- **Escanteios e cartões:** Poisson com λ = média de escanteios (cartões amarelos) do time A + a do time B, sem ajuste por adversário.

## 3. Exemplo real, com os números do código

Jogo: **SV Werder Bremen × Eintracht Frankfurt**, Bundesliga 25/26, 16/01/2026. Placar real: **3 × 3**. (Gerado por `experimentos/exemplo_calculo_v0.py`.)

- Jogos anteriores usados: liga 150; Werder 16 (7 em casa); Frankfurt 17 (9 fora).
- Média da liga: 3,26 gols e 2,99 xG por jogo (então 1,63 gols por time).

**Mandante Werder Bremen** (forma LDLLD; 1,12 gols/jogo; xG ponderado 1,00/jogo):

| Parcela | Peso | Fator | Contribuição |
|---|---|---|---|
| xG ponderado | 0,3529 | 0,6667 | 0,2353 |
| gols | 0,2941 | 0,6902 | 0,2030 |
| finalizações | 0,0235 | 0,9075 | 0,0214 |
| forma (pontos/2) | 0,1765 | 0,2000 | 0,0353 |
| contexto casa | 0,1176 | 0,7954 | 0,0936 |
| posse | 0,0353 | 0,9740 | 0,0344 |
| **soma** | | | **0,6229** |

Ataque = 0,6229 × eficiência 0,8000 = **0,4983**.

**Visitante Frankfurt** (forma LDDWL; 2,06 gols/jogo; xG 1,36/jogo): soma 0,9683 × 0,8000 = **0,7746**.

**Defesas:** Werder 0,9925 e Frankfurt 0,9960 (praticamente iguais, como previsto pelo peso de 5%).

```
λ_casa = 0,4983 × (1/0,9960) × 1,630 × 1,25 = 1,0194
λ_fora = 0,7746 × (1/0,9925) × 1,630        = 1,2722
```

**Resultado do motor:** casa 29,7% · empate 28,1% · fora 42,2% (soma 1,000000); Over 2,5 = 40,2%; Ambos Marcam = 46,0%; placar 3 × 3 = 0,61%. A massa da tabela 0..10 gols é 0,99999988 (o que falta é a cauda acima de 10 gols).

**Leitura:** o jogo acabou 3 × 3 (6 gols), enquanto o motor esperava λ total de 2,29 e dava só 40% ao Over 2,5. O fator "eficiência" fixo em 0,8000 está presente nos dois times (a coluna de grandes chances convertidas nunca foi preenchida no banco), o que reduz os dois λ em 20%.

## 4. Como o desempenho é medido

Veja `docs/BACKTEST.md` (métricas Brier, log loss e RPS, curvas de calibração e intervalos de incerteza).


## 5. v0-corrigida: as correções, uma a uma (Etapa b)

Implementadas em `experimentos/v0c.py` (o motor real não muda). Cada uma é uma chave liga/desliga.

| Correção | O que muda | Fórmula / regra |
|---|---|---|
| **B1** xG ausente = `None` | Jogos com xG 0 nos dois lados deixam de contar como "xG = 0". As médias de xG usam só jogos com xG; sem nenhum, o termo de xG some e os outros pesos são renormalizados (o modelo cai para gols). | `xG por jogo = Σ xG ÷ nº de jogos COM xG` |
| **B2a** eficiência neutra | `big_chances_scored` nunca foi preenchido (0 em todo o banco); a conversão valia 0 e multiplicava o ataque por 0,8. | `eficiência = 1,0` se `big_chances_scored = 0` |
| **B2b** forma reescalada | A forma entrava como `pontos/2` (média da liga ≈ 0,69). | `fator da forma = pontos por jogo do time ÷ pontos por jogo da liga` (só jogos anteriores) |
| **B3** defesa com peso real | O peso de 5% deixava a defesa em ≈ 1,0 para todos. | `defesa = w · média dos fatores + (1−w) · 1`, com `w` em {5, 25, 50, 75, 100}% **escolhido online** |
| **B4** mando equilibrado | Tira a dupla contagem do mando e ancora o total à liga. | `λ_casa = ataque · fragilidade · μ_casa`; `λ_fora = ataque · fragilidade · μ_fora` (μ = média de gols da liga como mandante/visitante, só passado); o fator de contexto é dividido pela média da liga naquele lado |
| **B5** matriz normalizada | A tabela de placares 0..10 perde a cauda. | `P(h,a) ← P(h,a) ÷ Σ P` |

Além disso, testado à parte (não é correção estrutural): **fator de escala** do λ (global, por competição e total forçado ao nível da liga). Resultados e leitura em `RELATORIO_ETAPA_B.md`.

**Baselines (Etapa b):**
- *Poisson-liga:* `λ_casa = (soma de gols do mandante na competição + 10·média global) / (jogos + 10)` e análogo para o visitante, só jogos anteriores.
- *Elo:* `E = 1 / (1 + 10^(−(R_casa − R_fora + mando) / 400))`; atualização `R ← R + K · G · (resultado − E)` com `G` o multiplicador de saldo do Elo de futebol (1; 1,5; (11+saldo)/8); empate `P(E) = taxa_da_competição · 4E(1−E)`, `P(casa) = E − P(E)/2`, `P(fora) = 1 − E − P(E)/2`.


## 6. v1: modelo de ataque e defesa regularizado (desenvolvimento)

Código: `experimentos/v1_modelo.py`. Resultados: `RELATORIO_ETAPA_V1.md`.

**Ideia em uma frase:** em vez de somar comparações com pesos escolhidos à mão, a v1 **estima** a força de cada time ajustando um modelo de gols ao histórico, e deixa o modelo "puxar" times com pouco histórico para a média (isso é o shrinkage).

**O modelo.** Para um jogo com mandante *i*, visitante *j*, competição *c*:

```
gols esperados da casa  : λ_casa = exp( μ0 + ν_c + h0 + η_c + (γ_i − γ_j)/2 + (ω_i + ω_j)/2 )
gols esperados do fora  : λ_fora = exp( μ0 + ν_c            − (γ_i − γ_j)/2 + (ω_i + ω_j)/2 )
```

- `μ0 + ν_c`: **nível de gols da competição** (a "ancoragem" do total).
- `h0 + η_c`: vantagem de mando global mais o ajuste da competição.
- `γ` (força): quanto o time vence; só a **diferença** entre as forças divide o placar (decide o 1X2).
- `ω` (abertura): quanto os jogos do time têm gols; só a **soma** mexe no total de gols.
- Isso é o mesmo que ataque `α=(γ+ω)/2` e defesa `β=(γ−ω)/2`, com `log λ_casa = ... + α_i − β_j`.

**Como os parâmetros são estimados.** Maximiza-se `Σ w_m [ y_h·log λ_h − λ_h + y_a·log λ_a − λ_a ]` (verossimilhança de Poisson) **menos** uma penalidade `½[λν Σν² + λη Ση² + λγ Σγ² + λω Σω²]`. A penalidade é o shrinkage: quanto maior, mais o parâmetro é puxado para 0 (= time ou liga médios). Usa-se λω muito maior que λγ para que o total de gols de cada jogo fique perto do nível da competição.

**Pesos de cada jogo antigo.** `w = 0,5^(dias desde o jogo ÷ meia-vida) × κ`, onde `κ` (< 1) reduz o peso de jogos de **temporadas anteriores** da mesma competição (o "prior da temporada anterior"). Assim jogos antigos valem menos, mas continuam informando times com poucos jogos novos.

**xG.** Quando o jogo tem xG, a "contagem de gols" usada no ajuste é `α·gols + (1−α)·xG`; sem xG, usa-se só os gols (xG ausente nunca vira zero).

**Rating compartilhado.** `γ_i` e `ω_i` pertencem ao **time**, não ao time dentro de uma competição: o mesmo rating serve para a liga, a copa e os jogos continentais.

**Exemplo à mão (um jogo):** com `μ0 + ν_c = 0,10` (nível ≈ 1,10 gols por time), mando `h0 + η_c = 0,25`, `γ_i = +0,40`, `γ_j = −0,20`, `ω_i = ω_j = 0`:
`s = (0,40 − (−0,20))/2 = 0,30`;
`λ_casa = exp(0,10 + 0,25 + 0,30) = exp(0,65) = 1,92`; `λ_fora = exp(0,10 − 0,30) = exp(−0,20) = 0,82`.
Total esperado = 2,74 gols; o time mais forte em casa tem muito mais chance de vencer. (Com `ω` ≠ 0 o total sobe ou desce conforme a "abertura" dos dois times.)

**Do λ às probabilidades.** `v1_modelo.distribuicao_placar` converte os dois λ em uma tabela de placares de 0 a 10 gols **normalizada** (hoje Poisson independente). A etapa (c) pode trocar essa função por Dixon-Coles sem mexer no resto.

**Hiperparâmetros** (`λγ`, `λω`, meia-vida, `α`, `κ`): escolhidos por **validação temporal aninhada** (cada bloco usa só dados anteriores a ele; critério: log loss do placar exato). Detalhes em `docs/BACKTEST.md`, seção 7.


## 7. Etapa (c): Dixon-Coles, recalibração e descanso (medidos; nenhum entrou)

Código em `experimentos/v1_modelo.py` (Dixon-Coles e descanso) e `experimentos/recalibracao.py`.

**Dixon-Coles.** O Poisson independente subestima ou superestima os placares baixos (0×0, 1×0, 0×1, 1×1). Dixon-Coles multiplica esses 4 placares por um fator `τ` e renormaliza:

```
τ(0,0) = 1 − λ_casa·λ_fora·ρ    τ(0,1) = 1 + λ_casa·ρ    τ(1,0) = 1 + λ_fora·ρ    τ(1,1) = 1 − ρ    (τ = 1 nos demais)
```

Com ρ < 0 aumentam 0×0 e 1×1 e diminuem 1×0 e 0×1. Exemplo à mão (λ_casa = λ_fora = 1, ρ = −0,1): `τ(0,0) = 1,1`, `τ(1,1) = 1,1`, `τ(1,0) = τ(0,1) = 0,9`. O ρ é estimado **online** por máxima verossimilhança perfilada: com os λ já ajustados, escolhe o ρ da grade (−0,20 a +0,20) que maximiza `Σ w·log τ` nos jogos de placar baixo de treino. Resultado: ρ médio −0,0474, **sem melhora mensurável**.

**Recalibração.** Se o modelo diz 60% e acontece em 55%, a recalibração aprende a "corrigir" o número. Platt (2 parâmetros): `p' = σ(a·logit(p) + b)`; Beta (3): `p' = σ(a·ln p − b·ln(1−p) + c)`; isotônica: uma escada crescente por PAV, só com ≥ 1.500 previsões de treino. Aplicada **online** (só previsões passadas com resultado conhecido há ≥ 1 dia, refit semanal, calibrador único para todas as ligas). Resultado: **sem melhora mensurável**.

**Descanso.** Covariável `(descanso do mandante − do visitante)/7` (dias desde o jogo anterior do time em qualquer competição do banco, limitados a 7), com coeficiente β: `log λ_casa += β·d`, `log λ_fora −= β·d`. Resultado: **sem melhora**; o coeficiente bruto é negativo (times mais fortes jogam mais vezes) e o centrado no hábito do time fica ≈ 0.

**Mando por competição só em copas e mistos** (exploratório, seção 5 de `RELATORIO_ETAPA_C.md`): ligas com mando global; copas e mistos com `η_c` por competição encolhido. As copas passam de Brier 0,6312 para 0,6119.


## 8. Etapa (d): escanteios e cartões amarelos (desenvolvimento, sem confirmação)

**Alvo:** contagem de escanteios (ou amarelos) de cada lado em um jogo, e o **total**. **Dados:** só jogos com dado (regras de "sem dado" e de cobertura ≥ 90% em `docs/DECISOES.md`, H11).

**Modelo de contagem** (`experimentos/modelo_d.py`), por lado:

```
log λ_casa = μ0 + ν_c + (h0 + η_c) + a[time da casa] + d[time de fora] + r[árbitro]
log λ_fora = μ0 + ν_c              + a[time de fora] + d[time da casa] + r[árbitro]
```
- `ν_c`, `η_c`: nível e mando da competição (encolhidos para o global, penalidade λ_competição); `a`: tendência **própria** do time; `d`: tendência do **rival** (quanto ele faz o adversário produzir); `r`: árbitro (só na variante L3).
- Ajuste: máxima verossimilhança de Poisson com penalidade ridge em cada bloco de parâmetros e peso `0,5^(dias/meia-vida)` por jogo, reajustado a cada 7 dias só com jogos anteriores (L-BFGS próprio).
- **Distribuição:** binomial negativa de média m e tamanho k (variância m + m²/k). `1/k` por **momentos** nos dados de treino: `1/k = Σ w((y−m)² − m) / Σ w m²`, limitado a [0,005; 2] (0,005 = Poisson). O **total** usa a sua própria dispersão: `NB(λ_casa + λ_fora, k_total)`, porque os dois lados **não são independentes** (escanteios: correlação −0,23 entre os resíduos; amarelos: +0,15).
- **Over/Under de linha x,5:** `P(total > x,5) = 1 − Σ_{y ≤ x} pmf(y)`.
- **Baselines:** (B1) média da liga por lado, `(Σ y + 10·média global)/(n + 10)`, Poisson e NB; (B2) o mesmo com meia-vida de 365 dias; (B3) frequência empírica da competição encolhida para a global com 10 jogos.
- **Métricas:** log score do total `−ln pmf(y)`; RPS do total; Brier e log loss do Over/Under; log score por time. IC95 por bootstrap pareado (2.000 reamostragens).


## 9. Studio: análises estatísticas — PROPOSTA aprovada em 25/11/2026; Etapas 1 a 4 implementadas (9.8, 9.9, 9.11 e 9.12); regra de dado ausente corrigida em 9.10

Cálculos das quatro ideias do Studio (decisão H39 em `DECISOES.md`). Valem para **times, jogadores e campeonatos**, sobre o **mesmo recorte** de filtros do Comparador (`AnalysisInput`: campeonato, temporada, tipo de campeonato, mando, período do jogo, últimos N jogos, datas, adversário, minutos mínimos, posição). Tudo é calculado em Python puro (módulo `statistics`, sem dependência nova), só com dados já no banco: **nenhuma coleta, nenhuma escrita, nenhuma migração**.

### 9.0 Regras comuns (valem para as quatro ideias)

1. **Quais jogos entram.** Os mesmos de `query_matches`: status `finished` (o catálogo só tem `finished` e `scheduled`; hoje 9.393 encerradas e 4.384 agendadas), fora os marcados `result_verified = false` e, como em todas as listas públicas, sem o adiado já remarcado (`hide_superseded`). **Adiados e cancelados nunca entram**: no catálogo ficam como `scheduled` (o status real está em `source_coverage.provider_status`) e não têm placar. Partida em andamento também não entra (ainda não é `finished`).
2. **Dado ausente: depende do tipo de métrica (regra revista em 25/11/2026, ver 9.10).** (a) **Contagens validadas** (cartões, faltas, impedimentos, defesas, gols, desarmes etc., lista em 9.10): dentro de um jogo **com estatísticas coletadas**, a chave ausente vale **0**, porque a fonte omite a chave quando o valor é zero; o denominador é o nº de jogos com estatísticas. (b) **Jogo sem nenhuma estatística coletada**, **taxas, nota, modelo (xG, xGOT, xA, rating), posse, percentuais, rastreamento e as contagens que não dá para validar**: ausente continua "sem dado" e **nunca vira zero**; o jogo sai daquela métrica (o jogo continua valendo para as outras) e o `n` (`samples`) diminui. Hoje 8.212 dos 9.393 jogos encerrados (87%) têm estatísticas de evento e, numa amostra de 3.000 delas, ~77% trazem xG. **Toda** resposta devolve o `n` usado e o total de jogos do perfil e a tela mostra "N de M jogos com estatísticas" (contagens validadas) ou "com esta métrica" (as demais).
3. **Gols e resultado** vêm do placar do `Match` (sempre presente num jogo encerrado), então gols, saldo, pontos e sequências **não** dependem de estatísticas de evento.
4. **Amostra mínima** (abaixo dela o cálculo não é feito e a tela diz "amostra insuficiente", em vez de mostrar um número fraco):

| O quê | Mínimo |
|---|---|
| Time no recorte | 5 jogos com a métrica |
| Jogador no recorte | 5 jogos e 300 minutos no total |
| Campeonato no recorte | 30 jogos com a métrica |
| Grupo de comparação (pares) | 8 times · 20 jogadores · 5 campeonatos |
| Correlação | 10 pares de valores (aviso "baixa precisão" abaixo de 30) |
| Sequência | sem mínimo (uma sequência de 0 é válida); o cartão mostra "em N jogos" |

5. **Ordem dos jogos** (sequências e médias móveis): por data; empate de data desempata pela rodada. A série de um perfil é **só dos jogos do recorte** (se o recorte inclui copas, as copas contam).
6. **Sentido da métrica.** Cada métrica ganha a marca "mais é melhor", "menos é melhor" ou "neutra" (gols marcados e xG: mais; gols sofridos, faltas e cartões: menos; escanteios e posse: neutras). O percentil mostra sempre a **posição do valor** (0 = o menor, 100 = o maior); a marca só decide a cor e a seta, **sem inverter o número**.
7. **Desempenho.** Todas as contas partem de uma carga em lote única (ver 9.5), em vez de consultar `event-stats` jogo a jogo como o Comparador faz hoje (1 consulta por jogo e por lado).

### 9.1 Comparação com a média da liga, desvio-padrão e percentil

**Onde aparece.** Na tabela comparativa do Comparador, cada métrica ganha três colunas pequenas por perfil: **média dos pares**, **desvio (z)** e **percentil**, mais uma barra "onde está dentro do grupo". Um seletor "Comparar com: toda a competição · mesma posição (jogadores) · mesmo tipo de campeonato" define os pares. Ao passar o mouse aparecem a fórmula e o `n`.

**Grupo de comparação (pares).** Todos os perfis do mesmo tipo **no mesmo recorte**. Para times: os demais times da mesma competição/temporada, com o mesmo mando, período e "últimos N jogos" aplicados a cada um. Para jogadores: os jogadores da mesma competição/temporada (e mesma posição, se o filtro estiver ligado) com o mínimo de minutos. Para campeonatos: os campeonatos do mesmo tipo e temporada. Pares que não chegam à amostra mínima não entram.

**Fórmulas.** Para uma métrica, `x_i` é a média por jogo do perfil `i` (só nos jogos em que a métrica existe) e `N` é o número de pares válidos, **incluindo** o próprio perfil:

- Média dos pares: `μ = (1/N) · Σ x_i`
- Desvio-padrão entre pares (amostral): `σ = √( Σ (x_i − μ)² / (N − 1) )`
- Desvio do perfil: `z = (x − μ) / σ` (quantos desvios acima ou abaixo da média; se `σ = 0`, mostra "—")
- Percentil (posto médio): `P = 100 · ( #{x_i < x} + 0,5 · #{x_i = x} ) / N`, onde `#{x_i = x}` conta o próprio perfil e os empates. Exemplo: 20 times, o 3º maior valor, sem empate: `P = 100 · (17 + 0,5) / 20 = 87,5`.
- Intervalo de 95% da média do próprio perfil: `x ± t(0,975; n−1) · s/√n`, com `s` o desvio dos valores jogo a jogo e `n` o nº de jogos com a métrica.

**Em linguagem simples.** A média da liga é "o time típico". O desvio-padrão diz o quanto os times costumam se afastar do típico. O `z` diz a distância do perfil em unidades desse afastamento: +1 é "um passo acima", +2 já é raro. O percentil diz "em 87 de cada 100 times o valor é menor". Nada disso diz que o time é bom ou ruim, só **onde está** na comparação.

**Cuidados.** (a) Times com poucos jogos dão médias instáveis: por isso o mínimo de 5. (b) Percentil de grupo pequeno (8 a 12) é grosseiro; a tela mostra "N pares". (c) Se a cobertura de xG do perfil for menor que 70% dos seus jogos, o percentil de xG fica oculto com aviso. (d) Pares com recortes de tamanhos diferentes são comparados por **média por jogo**, nunca por total.

### 9.2 Rankings (top N por métrica)

**Onde aparece.** Nova aba **Rankings** no Studio, ao lado de Comparador, Painéis, Cenários e Alertas. O usuário escolhe: tipo (times ou jogadores), métrica, ordem (maior ou menor), **top N** (5, 10, 20 ou 50), campeonato, temporada, mando, amostra (últimos N jogos ou temporada inteira) e, para jogadores, posição. Cada linha tem posição, nome (link para o perfil), valor, jogos, cobertura e o botão "Abrir no Comparador", que leva os perfis selecionados com o mesmo recorte.

**Modos de valor.** Média por jogo (padrão), total no recorte e, só para jogadores, **por 90 minutos**: `x90 = 90 · Σ valor / Σ minutos`.

**Regras.** Entra no ranking quem atinge a amostra mínima da tabela 9.0 (para "por 90", pelo menos 450 minutos); o mínimo aparece na tela e pode ser aumentado, nunca reduzido abaixo do piso. **Empates** dividem a posição (1, 2, 2, 4) e saem em ordem alfabética. Perfil sem a métrica (por exemplo, sem xG) **não aparece** no ranking dela; não é listado com zero. O rodapé informa "N perfis ranqueados · M ficaram de fora por amostra ou falta de dado".

**Em linguagem simples.** É o mesmo valor do Comparador (média por jogo no recorte), calculado para todos os perfis do recorte, ordenado e cortado em N.

### 9.3 Correlação entre métricas, com gráfico de dispersão

**Onde aparece.** No Comparador, novo bloco **Relação entre métricas** (depois do gráfico de tendência). O usuário escolhe a métrica X e a métrica Y (inclui "pontos no jogo" e "saldo de gols") e o modo:

- **Jogo a jogo:** cada ponto é um jogo do perfil (n até ~38 por temporada). Mostra a relação dentro do perfil.
- **Entre times:** cada ponto é a média de um time da competição (n ≈ 20). Mostra a relação na liga.

O gráfico de dispersão (SVG, uma cor por perfil, como o gráfico de tendência) traz a **reta de ajuste** e, ao passar o mouse, o jogo ou o time do ponto.

**Coeficientes.** Os dois são mostrados juntos:

- **Pearson** (relação linear): `r = Σ (x_i − x̄)(y_i − ȳ) / √( Σ (x_i − x̄)² · Σ (y_i − ȳ)² )`.
- **Spearman** (relação de ordem, resistente a valores extremos): é o Pearson calculado sobre os **postos** de x e de y (postos médios em caso de empate), `ρ`.
- **Reta de ajuste** (mínimos quadrados): `y = a + b·x`, com `b = r · s_y / s_x` e `a = ȳ − b·x̄`.
- **Número de jogos** `n`: pares em que X **e** Y existem. A tela mostra também quantos foram descartados por falta de dado.
- **Intervalo de confiança de 95% (transformação de Fisher):** `z = atanh(r)`, erro `EP = 1/√(n − 3)`, intervalo `tanh(z ± 1,96 · EP)`. Para o Spearman usa-se `EP = √(1,06/(n − 3))`. Vale para `n ≥ 10`; com `n < 30` a tela marca "baixa precisão".
- **p-valor (opcional, escondido por padrão):** `t = r · √((n − 2)/(1 − r²))`, com `n − 2` graus de liberdade.

**Em linguagem simples.** O coeficiente vai de −1 a +1: +1 é "quando um sobe, o outro sobe sempre", 0 é "sem relação visível", −1 é "um sobe, o outro cai". O intervalo mostra a **faixa plausível** do valor verdadeiro dado o tamanho da amostra: com 15 jogos, um `r = 0,40` pode ir de −0,13 a +0,77, ou seja, nem a direção se afirma. Se Pearson e Spearman divergirem em mais de 0,20, a tela avisa que valores extremos estão puxando a conta.

**Casos tratados.** Série constante (`σ = 0`): "—" com a explicação. `n < 10`: não calcula, só mostra o gráfico. Valor ausente em X ou Y: o jogo sai do par (nunca vira zero); partidas sem xG saem das correlações com xG e a tela mostra "xG em k de n jogos". Adiados, cancelados e em andamento: fora (9.0).

**Aviso fixo na tela, junto do número:** "Correlação não é causa. Times fortes tendem a ter mais posse **e** mais gols; o placar durante o jogo também altera a posse. Use como pista para investigar, não como explicação." Também aparece o aviso de comparações múltiplas ("quanto mais pares de métricas você testa, mais fácil é achar uma relação por acaso"). **Não** há matriz que testa todos os pares de uma vez na primeira versão.

### 9.4 Sequências e cartões de destaque

**Onde aparece.** (1) No Comparador, uma faixa **Destaques** por perfil, acima da tabela. (2) Na aba Rankings, uma faixa **Destaques da competição**.

**Sequências** (sobre os jogos encerrados do recorte, em ordem de data), para cada perfil: a **atual** (termina no último jogo) e a **melhor do recorte**:

| Sequência | Condição do jogo |
|---|---|
| Invencibilidade | não perdeu |
| Vitórias seguidas | venceu |
| Sem vencer | não venceu |
| Derrotas seguidas | perdeu |
| Sem sofrer gol | gols sofridos = 0 |
| Marcando | gols marcados ≥ 1 |
| Mais de 2,5 gols | gols no jogo ≥ 3 |

Uma sequência é o maior bloco consecutivo de jogos que cumprem a condição; o primeiro jogo que não cumpre **quebra** a sequência. Jogos ausentes (adiados, cancelados, não encerrados) não quebram nem contam: ficam fora da série. Só gols e resultado são usados, então **não dependem de xG nem de estatísticas de evento**. Cada cartão mostra "N jogos" e as datas de início e fim.

**Cartões de destaque da competição** (um valor, o dono e o `n`; mesmos mínimos de 9.0):

| Cartão | Cálculo |
|---|---|
| Melhor ataque | maior média de gols marcados por jogo |
| Melhor defesa | menor média de gols sofridos por jogo |
| Mais jogos sem sofrer gol | contagem de jogos com 0 gol sofrido |
| Melhor aproveitamento em casa / fora | `pontos / (3 · jogos)` |
| Maior xG por jogo | só entre times com xG em ≥ 70% dos jogos |
| Artilheiro e líder de assistências | total no recorte |
| Melhor nota média | mín. 5 jogos e 300 minutos |
| Mais cartões / mais faltas | média por jogo (neutro, sem juízo de valor) |

Empate no cartão mostra todos os empatados. Métricas neutras não levam o rótulo "melhor".

### 9.5 Custos de desempenho e cache

Hoje o Comparador chama `team_metrics` por jogo e por lado, e cada chamada consulta `ApiCache` (`event-stats:<id>`): uma competição de 380 jogos faz cerca de 760 consultas. Para as ideias 1 a 3 isso não escala. Proposta: uma carga em lote única.

| Ideia | Consultas por pedido (uma competição-temporada, ~380 jogos) | Cache |
|---|---|---|
| Base comum (carga em lote) | `Match` do recorte (1) + `event-stats` dos jogos por `cache_key__in`, em blocos de 500 (≤ 1) + `PlayerMatchStat` do recorte (1, só jogadores) = **2 a 3** | resultado por perfil em memória do pedido |
| 1. Média da liga / percentil | base comum; contas em Python (~20 perfis × ~40 métricas, milissegundos) | 10 min por recorte, chave com nº de jogos encerrados do recorte e versão do cálculo |
| 2. Rankings | base comum; jogadores: ~10 mil linhas de `PlayerMatchStat` por competição-temporada, agregadas em Python (estimativa < 1 s; **a medir**) | 10 min por recorte |
| 3. Correlação | uma série por perfil (já carregada) ou 1 ponto por time; n ≤ 760 pontos | sem cache (barato) |
| 4. Sequências e cartões | só `Match` (**1 consulta**, sem JSON) | sem cache para sequências; cartões 10 min |
| Extra: rodada completa | nenhuma nova (usa a lista já filtrada do cenário) | nenhuma |

Chave de cache: `studio:<ideia>:<hash do recorte>:<partidas encerradas do recorte>`. Como o número de jogos encerrados entra na chave, um jogo que termina invalida o cache sozinho. Permissões: reutilizam `studio_compare`, `studio_filters` e `studio_charts` (nenhuma chave nova de plano, portanto **sem migração** em `billing`).

### 9.6 Extra: cenário de rodada completa (aba Cenários)

Um seletor **Rodada** (a lista de jogos, já filtrada pelo item 1 da H39, passa a trazer `matchday`) e atalhos aplicados a **todos os jogos restantes da rodada**: "mandantes vencem" (1×0), "empates" (0×0), "visitantes vencem" (0×1) e "limpar a rodada". O cálculo do cenário não muda; os atalhos só preenchem vários placares de uma vez, e o limite de 100 jogos por cenário continua valendo (uma rodada tem no máximo 10). Jogos da rodada já encerrados ou fora da lista são ignorados, e a tela mostra "preenchi k de m jogos".

### 9.7 Testes propostos

- **Unidade, valores calculados à mão** (e conferidos contra scipy fora do projeto, com as constantes gravadas no teste): média, σ amostral, `z` e percentil por posto médio, com e sem empate; Pearson e Spearman com empates; intervalo de Fisher; reta de ajuste; `r = ±1`; série constante; `n` = 9 (não calcula) e `n` = 10 (calcula, "baixa precisão").
- **Dado ausente:** jogo sem xG sai da média e da correlação sem virar zero e `samples` cai; perfil com cobertura < 70% esconde o percentil de xG.
- **Partidas fora do recorte:** adiado, remarcado, cancelado (`result_verified=false`) e em andamento não entram em nenhuma conta; as sequências não quebram por jogo ausente.
- **Rankings:** empates 1-2-2-4, mínimo de amostra, "por 90", jogador sem a métrica fora da lista.
- **Sequências:** casos de borda (série vazia, uma só partida, empate na data desempatado pela rodada).
- **Desempenho:** `assertNumQueries` com teto (≤ 4 consultas por pedido, independente do nº de jogos); o 2º pedido idêntico vem do cache, que é invalidado quando um jogo termina.
- **Segurança e consistência:** sem plano com a permissão, 403; os cálculos não escrevem nada no banco (`CaptureQueriesContext` sem `INSERT/UPDATE/DELETE`); resultado oficial e cache da projeção intactos.
- **Frontend:** o projeto não tem testes de frontend hoje; proposta de checar tipos e build (`tsc` e `vite build`) e uma checklist manual por tela, e só então avaliar Vitest.

### 9.8 Etapa 1 — IMPLEMENTADA (25/11/2026): carga em lote + ideia 1 (comparação com a média da liga)

Decisões do usuário aplicadas: grupo de comparação = **toda a competição** ("mesma posição" e "mesmo tipo" ficam para depois); mínimos mantidos (time 5 jogos; jogador 5 jogos e 300 min; grupo 8 times ou 20 jogadores; campeonato 30 jogos e 5 campeonatos); **p-valor escondido** (não existe na Etapa 1); novo aviso **"amostra pequena"** quando o perfil tem menos de 10 jogos com a métrica. Ajustes: "dados até DD/MM" na tela e na API; aviso de que percentil e z **não ajustam pela força dos adversários**.

**Onde está.** `apps/studio/stats.py` (estatística pura), `apps/studio/comparison.py` (carga em lote, grupo de pares, cache), `apps/studio/analysis.py` (`analyze(..., with_comparison=True)`; só o endpoint `POST /studio/analysis/` pede a comparação; relatório CSV/HTML e alertas não mudam) e `apps/catalog/metrics.py` (`periods` e `team_metrics` aceitam um cache opcional; sem ele o comportamento é o antigo). Tela: aba Comparador, seletor "Valores da tabela" → **Comparação com a liga**.

**Resposta da API** (`POST /studio/analysis/`), além do que já existia:
- `data_until`: data/hora (UTC) do último jogo encerrado do recorte (a tela mostra `DD/MM` no horário de Brasília); `comparison_notes`: os avisos fixos.
- Em cada perfil, `comparison`: `available`, `reason` (por que não há comparação), `peer_label`, `min_peers`, `min_games`, `data_until` e `metrics[chave]`. Cada métrica traz `status`, `samples` (jogos com a métrica), `games` (jogos do perfil no recorte), `coverage`, `small_sample`, `direction` e, quando `status = ok`: `value`, `peers`, `peer_mean`, `peer_sd`, `z`, `percentile` e `ci95`.
- `status`: `ok`; `sem_variacao` (os pares têm o mesmo valor, sem z); `amostra_insuficiente` (abaixo do mínimo do perfil); `cobertura_baixa` (xG ou xGOT em menos de 70% dos jogos do perfil); `grupo_pequeno` (menos de 8 times, 20 jogadores ou 5 campeonatos válidos).

**Fórmulas implementadas** (iguais às de 9.1): média dos pares `μ = Σx_i / N`; desvio-padrão amostral `σ = √(Σ(x_i − μ)² / (N − 1))`; `z = (x − μ)/σ`; percentil por posto médio `P = 100 · (#{x_i < x} + 0,5 · #{x_i = x}) / N`; intervalo de 95% da média do perfil `x ± t(0,975; n − 1) · s/√n`, com `s` o desvio amostral dos valores jogo a jogo do próprio perfil (calculado por Welford). `t` vem da tabela de Student até 30 graus de liberdade e, acima, da expansão de Cornish-Fisher (conferido: df 31 = 2,0395; 40 = 2,0211; 60 = 2,0003; 120 = 1,9799). Os pares incluem o próprio perfil.

**Quem são os pares.** Times: os times da mesma competição, no mesmo recorte (temporada, datas, mando, período, "últimos N jogos" aplicado a **cada** par). Jogadores: os jogadores da mesma competição e recorte (mesmo mando, minutos mínimos e "últimos N jogos" por jogador); só entram com 5 jogos e 300 min. Campeonatos: todos os campeonatos do recorte (temporada, tipo de campeonato, datas), com 30 jogos. **Sem campeonato escolhido** (times e jogadores) ou **com filtro de adversário** não há comparação, e a tela diz o motivo (a data continua aparecendo).

**Dado ausente.** (Regra revista em 25/11/2026, ver 9.10: nas contagens validadas, jogo com estatísticas e chave ausente conta 0.) Nas demais métricas, um jogo sem a métrica sai daquela métrica (nunca vira zero), e a tela mostra "n de m jogos". Cobertura de xG/xGOT abaixo de 70% dos jogos do perfil oculta o percentil, com aviso. Adiados, cancelados, não verificados e em andamento não entram (regras de 9.0, as mesmas do Comparador). Verificado nos testes contra outra competição, outra temporada, agendado com placar, adiado e `result_verified=false`.

**Sentido da métrica** (só cor da barra do percentil; o número nunca é invertido): "mais é melhor" para gols marcados, xG, xGOT, xA, finalizações, nota, gols, assistências, passes decisivos, grandes chances, passes certos, duelos e desarmes ganhos, defesas e similares; "menos é melhor" para gols sofridos, faltas, cartões, erros que levam a finalização/gol, perdas de posse, desarmado, disputas perdidas, gols contra e pênaltis cometidos; as demais (por exemplo, posse de bola, escanteios e gols por jogo do campeonato) são neutras, com barra cinza.

**Desempenho e cache.**
- Carga em lote: `Match` do recorte (1 consulta, só as colunas necessárias) + `event-stats` por `cache_key__in` (**1 consulta por 500 partidas**, em vez de 1 por partida e lado) ou `PlayerMatchStat` (1 consulta), mais 1 consulta de carimbo (nº de jogos encerrados e data do último, `COUNT`/`MAX`).
- Cache de 10 min (memória do processo), chave `studio:peers:1:<hash do recorte>:<nº de jogos encerrados>:<data do último>`: um jogo que termina muda a chave e invalida sozinho. Perfis com o mesmo recorte no mesmo pedido compartilham a carga.
- O Comparador, **mesmo sem a comparação**, passou a usar a carga em lote para as próprias estatísticas do perfil (os números ficaram idênticos: 1.072 médias conferidas na Série A 2026).
- Medido (Série A 2026, 360 jogos, Neon remoto): ver H40 em `DECISOES.md`.

**Testes** (`apps/studio/tests_comparison.py`, 19 testes): valores calculados à mão (liga sintética de 8 times: média 3,5, σ = √6, z = 1,4289, percentil 93,75; gols sofridos com sentido "menos é melhor"; IC com variância própria; jogadores com 20 pares e 300 min; campeonatos); dado ausente nunca zero (xG em 8 de 14 jogos); amostra pequena (< 10) e insuficiente (< 5); grupo pequeno; sem campeonato/com adversário; partidas fora do recorte; "últimos N jogos" em todos os pares (conferido por força bruta); orçamento de consultas (≤ 4 frio, 1 quente, constante com o dobro de jogos) e invalidação do cache; sem escrita no banco; 403 sem permissão; e igualdade entre a carga em lote e o caminho antigo, jogo a jogo.

**Limitações conhecidas da Etapa 1.**
1. **Não ajusta pela força dos adversários** (aviso na tela): um time que pegou rivais fracos aparece melhor.
2. Só o grupo "toda a competição". Sem "mesma posição" e sem "mesmo tipo de campeonato".
3. Média entre times é sem peso (cada time vale 1), e o percentil de grupos de 8 a 12 é grosseiro (a tela mostra o número de pares).
4. Com "temporada" em branco, os pares juntam todas as temporadas do recorte (a média de cada time é sobre todas elas).
5. O primeiro pedido de jogadores (cache frio) lê todas as linhas de `PlayerMatchStat` do recorte (~9 mil por competição-temporada) e leva alguns segundos; no campeonato com recorte amplo (um ano inteiro), as `event-stats` vêm em blocos de 500 jogos (cerca de 5 a 10 consultas). O cache de 10 min amortiza.
6. A cobertura de xG de 70% vale só para `expectedGoals` e `expectedGoalsOnTarget`; outras métricas parcialmente ausentes mostram apenas "n de m jogos".
7. O cache é em memória do processo (LocMem, como o resto do projeto): reiniciar o servidor o esvazia.

### 9.9 Ajustes da Etapa 1 e Etapa 2 (Rankings) — IMPLEMENTADOS (25/11/2026)

#### 9.9.1 Ajustes na comparação com a liga (sem mudar nenhum cálculo) — a classificação por sentido foi REVISTA em 25/11/2026: ver 9.10.7
1. **Posse de bola é métrica NEUTRA** (barra cinza, sem juízo de valor), como escanteios.
2. Nas métricas de "**menos é melhor**" a célula traz a legenda "**menor = melhor**" junto do percentil. O número continua sendo a posição do valor (0 = o menor, 100 = o maior), **não é invertido**.
3. Nova linha entre os avisos: "**Diferenças pequenas (z entre −0,5 e +0,5) são ruído: os intervalos de confiança se sobrepõem.**" (`comparison_notes` da API e tela).

**Classificação atual das métricas** (`direction()` em `apps/studio/comparison.py`; só decide a cor da barra e a legenda; as chaves vêm do catálogo `LABELS`):
- **Mais é melhor (22):** `goals_for` (gols marcados), `wins` (vitórias), `rating` (nota), `goals` (gols), `goalAssist` (assistências), `expectedGoals` (xG), `expectedGoalsOnTarget` (xGOT), `expectedAssists` (xA), `totalShots` (finalizações), `shotsOnGoal` (finalizações no alvo), `accuratePass` (passes certos), `passAccuracy` (precisão dos passes), `keyPass` (passes decisivos), `bigChanceCreated` (grandes chances criadas), `bigChanceScored` (grandes chances convertidas), `touchesInOppBox` (toques na área adversária), `totalPassToFinalThird` (passes ao terço final), `duelWon` (duelos ganhos), `wonTackle` (desarmes ganhos), `interceptionWon` (interceptações), `saves` (defesas), `goalsPrevented` (gols evitados).
- **Menos é melhor (13):** `goals_against` e `goalsConceded` (gols sofridos), `losses` (derrotas), `fouls` (faltas cometidas), `yellowCards`, `redCards`, `possessionLostCtrl` (perdas de posse), `dispossessed` (desarmado pelo adversário), `challengeLost` (disputas perdidas), `errorLeadToAShot` e `errorLeadToAGoal` (erros que levaram a finalização ou gol), `ownGoals` (gols contra), `penaltyConceded` (pênaltis cometidos).
- **Neutra (todas as demais, 90 chaves hoje),** entre elas: `ballPossession` (posse), `cornerKicks` (escanteios), `offsides`/`offsideGiven`/`totalOffside` (impedimentos), `draws`, `touches`, `totalPass`/`passes`, `totalTackle`, `totalClearance`, `totalCross`, `throwIns`, `freeKicks`, `goalKicks`, `hitWoodwork`, `minutesPlayed`, `kilometersCovered`, `topSpeed` e as métricas de condução/progressão e de volume em geral.
- **Casos que parecem inconsistentes e dependem da sua aprovação (nada foi alterado):** `errorsLeadToShot` (variante de chave do mesmo "erro que leva a finalização", hoje neutra, deveria acompanhar `errorLeadToAShot`: menos é melhor); `accuratePasses` (variante de `accuratePass`), `goalkeeperSaves` (variante de `saves`), `totalShotsOnGoal` (variante de `totalShots`): hoje neutras, e as irmãs são "mais é melhor"; `duelWonPercent`, `groundDuelsPercentage`, `aerialDuelsPercentage`, `dribblesPercentage`, `wonTacklePercent` (percentuais de acerto): hoje neutras; `duelLost`, `aerialLost`, `unsuccessfulTouch` (perdas): hoje neutras; `penaltyWon`, `penaltySave`, `bigChanceMissed` (menos é melhor, mais é melhor e menos é melhor, respectivamente, se for o caso).

#### 9.9.2 Rankings (top N por métrica): aba nova **Rankings** no Studio
**Uso.** O usuário escolhe: tipo (times ou jogadores), campeonato (obrigatório), temporada, métrica, valor (**média por jogo**, padrão, **total no recorte** ou, só para jogadores, **por 90 minutos**), ordem (maior ou menor), top N (5, 10, 20 ou 50), mando, amostra (temporada inteira ou últimos N jogos de cada perfil) e, para jogadores, posição. Em "Mínimos de amostra" pode **aumentar** (nunca reduzir) o mínimo de jogos e de minutos. O ranking mostra posição, nome (link para o perfil), time (jogadores), valor, jogos com a métrica (e "de M" quando há jogos sem ela) e minutos (jogadores); "amostra pequena" quando o perfil tem menos de 10 jogos com a métrica. Cabeçalho com "**Dados até DD/MM**" e os avisos. Rodapé: "**N perfis ranqueados · M ficaram de fora por amostra ou falta de dado**" (com a divisão entre sem a métrica e abaixo do mínimo). Botão "**Abrir no Comparador**": leva os perfis marcados (ou os 4 primeiros) com o mesmo recorte (campeonato, temporada, mando, amostra, métrica e posição).

**Fórmulas** (para cada perfil, sobre os jogos do recorte em que a métrica existe, entendendo "existe" pela regra de dado ausente revista em 9.10: nas contagens validadas, todo jogo com estatísticas; `n` = nº desses jogos, `x_j` = valor no jogo `j`, `min_j` = minutos do jogador no jogo `j`):
- Média por jogo: `Σ x_j / n`.
- Total no recorte: `Σ x_j`.
- Por 90 minutos (só jogadores): `90 · Σ x_j / Σ min_j`, com **os minutos somados só dos jogos em que a métrica existe**. Assim um jogo sem o dado não entra no denominador (tratar como zero diluiria o valor).
- Ordenação pelo valor escolhido (maior ou menor). **Empates** dividem a posição (1, 2, 2, 4) e saem em ordem alfabética (A→Z, sem distinguir maiúsculas); o empate na última posição do top N também aparece (a lista pode passar um pouco de N, e a tela avisa).

**Regras de amostra** (mínimos da tabela 9.0 como piso, que o usuário só pode aumentar): time ou jogador com pelo menos **5 jogos com a métrica**; jogador também com **300 minutos** (nos jogos com a métrica) ou **450 minutos** no modo "por 90". Quem não tem a métrica em nenhum jogo **fica fora da lista** (nunca entra com zero por falta de dado); um **zero verdadeiro** (jogou e a métrica foi 0) é dado e entra. **Revisto em 25/11/2026 (9.10):** nas contagens validadas, jogo com estatísticas e chave ausente **conta 0** (o jogador que nunca marcou aparece com 0 gol), e o `n` e os minutos do "por 90" são os de **todos os jogos com estatísticas**; nas métricas de taxa, nota e modelo vale o texto acima (só jogos com a métrica). Quem não atinge o mínimo também fica fora. Os dois grupos são contados no rodapé.

**Quais jogos e quem.** Os mesmos jogos de 9.0 (encerrados, verificados, sem adiado remarcado) e o mesmo "últimos N jogos" por perfil e filtro de mando do Comparador. Jogadores: contam as linhas em que o jogador foi titular ou jogou minutos (igual ao Comparador); o filtro de posição vale para o jogador. Linhas lançadas à mão (sem origem e sem a métrica no JSON) usam os campos do modelo, como no Comparador.

**Desempenho (o ponto crítico desta etapa).** O ranking de jogadores da Etapa 1 lia todas as ~60 métricas de cada linha e as processava em Python: **3,9 s com cache frio** (Série A 2026, 16.495 linhas). Medido onde estava o custo: leitura do banco **1,2 s**, processamento em Python **2,5 s**, e ler do JSON **só a métrica pedida mais os minutos** custa **0,17 s**. Solução (sem tabela nova e sem migração): o ranking lê do banco apenas a chave da métrica e `minutesPlayed` (`KeyTransform` sobre `extra_stats`) e agrega em Python só um número por linha. Resultado: **0,3 s frio (2 consultas) e 0,03 s com cache quente (1 consulta)**. Times reutilizam a carga em lote e o cache da Etapa 1 (mesma chave `studio:peers`): 4 consultas frias (carimbo, partidas, estatísticas, nomes) e 1 quente. Cache do ranking: 10 min, chave `studio:rank:1:<hash do recorte e da métrica>:<jogos encerrados>:<data do último>`.

**Limitações.** (1) Não ajusta pela força dos adversários (aviso na tela). (2) Um ranking por métrica: cada métrica nova faz uma leitura própria (barata) no primeiro pedido. (3) O recorte "sem temporada" junta todas as temporadas do campeonato (Série A, todas: 0,8 s, 917 jogadores). (4) O "time" mostrado ao lado do jogador é o time atual do cadastro, não necessariamente o do recorte. (5) A lista de métricas da tela é uma seleção; a API aceita qualquer chave de métrica (letras, números e `_`), e métricas sem dado resultam em "nenhum perfil atinge a amostra mínima". (6) Cartões de destaque e sequências ficam para a próxima etapa.

**Testes** (`apps/studio/tests_ranking.py`, 14 testes; mais 2 em `tests_comparison.py` para os ajustes): ranking de times à mão (valores, totais, ordem maior/menor, sentido "menor = melhor"); empates 1-2-2-4 em ordem alfabética e empate na última posição; piso de amostra, jogos mínimos que só sobem e "amostra pequena"; **métrica ausente nunca vira zero** (xG só em 4 times); jogos fora do recorte (agendado com placar, adiado, não verificado, outra competição, outra temporada) e `data_until`; jogadores (mínimos de 5 jogos e 300 min, jogador sem a métrica fora da lista, jogador com poucos jogos fora); **por 90** (90 · Σ gols / Σ min) e piso de 450 min; últimos N, mando e posição; linhas lançadas à mão; **igualdade com a média do Comparador** (times e jogadores, também conferida em 36 comparações com dados reais, sem divergência); orçamento de consultas (jogadores ≤ 3 frio, times ≤ 4 frio, 1 quente, constante com mais linhas) e invalidação do cache por jogo novo; sem escrita no banco; 403 sem permissão; validações (sem campeonato, N inválido, chave insegura, temporada sem jogos, "por 90" para times, posição para times).

### 9.10 Dado ausente em métricas de CONTAGEM: correção (25/11/2026) e nova classificação das métricas (Parte A)

#### 9.10.1 O defeito
A média por jogo das métricas de contagem (cartões amarelos, vermelhos e outras) dividia só pelos jogos em que a chave existe ("34 de 36"). Num jogo em que o time teve 0 cartões a fonte frequentemente **omite a chave**, e o jogo sumia da conta, inflando a média. Exemplo real (Série A 2026, Red Bull Bragantino, vermelhos): **0,857 ("7 de 36 jogos") em vez de 0,167 (6 vermelhos em 36 jogos)**; na tabela de maiores médias ele aparecia em 2º e o correto é 4º.

#### 9.10.2 Diagnóstico (somente leitura, Série A 2026: 360 jogos, 720 linhas time-jogo; e banco inteiro)
- **Cartões de time contra `MatchEvent` (jogos com estatísticas e eventos):** amarelos, chave presente em 706 linhas (estatística = eventos em 90,7%; os 66 que divergem têm a estatística maior que os eventos) e **ausente em 14, com 0 eventos de cartão em 14 (100%)**. Vermelhos: presente em 158 (concordância 95,6%) e **ausente em 562, com 0 eventos em 562 (100%)**. **Hipótese confirmada:** chave ausente = 0 cartões. A fonte é inconsistente (às vezes grava 0, às vezes omite): amarelos têm 44 zeros explícitos e 14 ausências; vermelhos, 73 zeros explícitos e 562 ausências.
- **Demais contagens de time:** sem equivalente em eventos, a validação foi cruzando com a **soma dos jogadores do mesmo time** (fonte independente dentro do provedor). Nas linhas com a chave ausente, a soma dos jogadores é 0 em 100% dos casos para `offsides` (72/72), `hitWoodwork` (366/366), `bigChanceCreated` (24/24), `bigChanceMissed` (68/68), `errorsLeadToShot` (298/298), `errorsLeadToGoal` (526/526), `goalkeeperSaves` (2/2), `punches` (252/252), `highClaims` (244/244) e `penaltySaves` (698/698).
- **Jogadores:** na Série A 2026, entre os que jogaram e têm estatísticas (11.395 linhas), **todas as contagens vêm presentes, com zeros explícitos** (gols presente em 100%); ali o "gols por 90" não muda. A omissão existe em outras fontes/temporadas: no banco inteiro, `goals` ausente em 927 linhas (33 jogos: Bundesliga e 2. Bundesliga 23/24 e LaLiga 2 26/27) e, nesses jogos, **Σ gols dos jogadores + gols contra do rival = placar em 100%** e eventos de gol = 0 em 926 de 927. `ownGoals`: ausente em 1.035 linhas, eventos de gol contra = 0 em 100%. Outras contagens de jogador: o total do time bate com a soma dos jogadores, tratando a ausência como 0, em 97,8% (faltas) a 100% (desarmes, interceptações, cortes, recuperações, desarmado, passes, passes certos, cruzamentos certos, bolas longas certas, finalizações bloqueadas, trave) dos lados-jogo comparáveis.
- **Veredito por métrica** (evidência = a fonte contra a qual foi validada):

| Métrica | Classe | Evidência |
|---|---|---|
| Time: `yellowCards`, `redCards` | **ausente = zero** | eventos de cartão: 100% |
| Time: `offsides`, `hitWoodwork`, `bigChanceCreated`, `bigChanceMissed`, `errorsLeadToShot`, `errorsLeadToGoal`, `goalkeeperSaves`, `punches`, `highClaims`, `penaltySaves` | **ausente = zero** | soma dos jogadores = 0 em 100% das ausências |
| Jogador: `goals`, `ownGoals` | **ausente = zero** | eventos de gol e placar: 100% |
| Jogador: `fouls`, `totalOffside`, `hitWoodwork`, `saves`, `totalTackle`, `interceptionWon`, `totalClearance`, `ballRecovery`, `dispossessed`, `totalPass`, `accuratePass`, `accurateCross`, `accurateLongBalls`, `blockedScoringAttempt` | **ausente = zero** | total do time = Σ jogadores com ausente = 0: 97,8% a 100% |
| Time: `bigChanceScored`, `fouledFinalThird`, `accurateThroughBall`, `diveSaves` | **não dá para validar** | sem equivalente em eventos, placar ou jogadores |
| Jogador: `goalAssist`, `wonTackle`, `wasFouled`, `touches`, `duelWon`/`duelLost`, `aerialWon`/`aerialLost`, `bigChanceCreated`, `bigChanceMissed`, `errorLeadToAShot`, `errorLeadToAGoal`, `punches`, `goodHighClaim`, `penaltySave`, `onTargetScoringAttempt`, `shotOffTarget` | **não dá para validar** | `goalAssist` só por nome (69% de concordância); os demais sem total do time comparável (`bigChanceCreated` bate 54%, `onTargetScoringAttempt` 91,8%, `shotOffTarget` 82,8%) ou com 0 a 2 comparações |
| Time e jogador: `expectedGoals`, `expectedGoalsOnTarget`, `expectedAssists`, `goalsPrevented`, `rating`, `avgRating`, `ballPossession`, percentuais (`passAccuracy`, `duelWonPercent`…), `numberOfSprints`, `kilometersCovered`, `topSpeed` | **ausente = sem dado** | taxa, nota, modelo ou rastreamento: ausente não é zero |
| Time: contagens sempre presentes na Série A 2026 (`fouls`, `cornerKicks`, `passes`, `totalTackle`, `interceptionWon`, `totalClearance`…) | sem ausência observada | a regra **não** se aplica (não há como validar fora da Série A) |

#### 9.10.3 A regra implementada (`apps/studio/zeros.py`)
- **Jogo com estatísticas coletadas** = jogo cujo `event-stats` (período ALL) traz as **chaves centrais** (posse `ballPossession` e finalizações `totalShotsOnGoal`, com valor nos dois lados); ver 9.10.9. Bloco **parcial** (sem alguma chave central) **não** preenche zero; blocos montados a partir de CSV ou do placar por período **não** contam como coleta.
- **Time, jogo completo:** em jogo com estatísticas, a contagem validada ausente vale **0**. Em jogo **sem nenhuma estatística coletada**, continua **sem dado** e fica fora. O 1º e o 2º tempo não são preenchidos.
- **Jogador:** a linha entra se tem estatísticas (`minutesPlayed` no JSON) e minutos > 0; contagem validada ausente vale 0. Linha sem estatísticas continua fora.
- **xG, nota, posse, percentuais, rastreamento e as contagens "não dá para validar":** ausente continua "sem dado" (a média e o `n` só contam os jogos que têm a métrica).
- **Denominador:** nas contagens validadas, o `n` passa a ser **todos os jogos com estatísticas** do perfil (e, no "por 90", os minutos de todos esses jogos). Nas demais métricas, segue sendo o nº de jogos com a métrica.
- **Tela:** a cobertura das contagens validadas aparece como "**N de M jogos com estatísticas**" (e "(contagem ausente = 0)" no detalhe); das demais, "jogos com esta métrica". A API informa `absent_rule` (`zero` ou `sem_dado`) por métrica na comparação e no ranking, e a linha de aviso descreve a regra.
- **Onde vale:** Comparador (média, total, gráfico de tendência e comparação com a liga), carga da comparação e Rankings (times e jogadores, inclusive linhas lançadas à mão). `VERSION` dos caches do Studio passou a 2.

#### 9.10.4 Antes e depois (Série A 2026 para times; Bundesliga 23/24 para jogadores)
| Exemplo | Antes | Depois |
|---|---|---|
| Red Bull Bragantino, vermelhos, média | 0,857 (7 de 36), 2º | **0,167 (36 de 36)**, 4º |
| Red Bull Bragantino, amarelos, média | 2,882 (34 de 36), 2º | **2,722 (36 de 36)**, 2º |
| Flamengo, vermelhos, média | 0,700 (10 de 36), 6º | **0,194 (36 de 36)**, 2º |
| Corinthians, vermelhos, média | 0,600 (10 de 35), 8º | **0,171 (35 de 35)**, 3º |
| Palmeiras, vermelhos, média | 0,455 (11 de 37), 17º | **0,135 (37 de 37)**, 11º |
| Flamengo, amarelos, média | 2,143 (35 de 36) | **2,083 (36 de 36)** |
| Florian Kainz (5 gols), média / por 90 | 0,167 (30 de 33) / 0,230 (1.954 min) | **0,152 (33 de 33) / 0,204 (2.210 min)** |
| Schwäbe, Paqarada, Hübers, Chabot (0 gol) | 0,000 (28 a 31 de 31 a 34) | 0,000 (todos os jogos) |

Ao rodar o Comparador para os 20 times da Série A 2026, **200 médias mudaram, todas de contagens da lista validada** (nenhuma métrica fora dela mudou) e `penaltySaves` passou a existir em 8 times.

#### 9.10.5 Onde mais o erro existia (e onde não)
- **Existia no Studio** (Comparador, comparação com a liga e Rankings, etapas 1 e 2): corrigido.
- **Existia nas telas públicas de perfil** (`apps/catalog/profiles.py`): **corrigido em 25/11/2026** (decisão 4 do usuário), só nas métricas validadas; antes e depois em 9.10.11.
- **Não existe no motor de previsão v0** (`apps/predictions/collector.py`): soma colunas do `Match` (valor padrão 0) e divide por `matches_played` (jogos disputados) ou `n`. **Os experimentos tratam o zero real de amarelos desde a H11**: 0×0 só é "sem dado" quando o jogo não tem nenhuma outra estatística; com outras estatísticas, o zero é real (118 zeros reais e 688 sem dado). Conferido, sem mudança.

#### 9.10.6 Limitações
(1) A validação de muitas contagens de jogador é indireta (soma do time) e cobre o provedor inteiro, não cada liga. (2) Contagens "não dá para validar" seguem como estavam: ver a tabela. (3) O 1º e o 2º tempo não recebem o preenchimento. (4) "Jogo com estatísticas" é decidido pelo bloco de estatísticas do jogo, não por cada métrica (um jogo com estatísticas parciais é tratado como completo). (5) A divergência de 9% entre cartões da estatística e eventos (estatística maior) não foi investigada; o preenchimento não depende dela.

#### 9.10.7 Classificação das métricas por sentido (Parte A, só cor, sem mudar números)
Alinhamento das variantes de chave às irmãs: `errorsLeadToShot` e `errorsLeadToGoal` (menos é melhor, como `errorLeadToAShot`/`errorLeadToAGoal`); `totalShotsOnGoal` (mais é melhor, como `totalShots`); `accuratePasses` e `goalkeeperSaves` seguem as irmãs, que passaram a neutras. Percentuais de acerto (`duelWonPercent`, `groundDuelsPercentage`, `aerialDuelsPercentage`, `dribblesPercentage`, `wonTacklePercent`): **mais é melhor**. Perdas (`duelLost`, `aerialLost`, `unsuccessfulTouch`): **menos é melhor**. **Passam a neutras** as contagens brutas que dependem do estilo de jogo: `saves`, `wonTackle`, `interceptionWon`, `accuratePass`, `totalPassToFinalThird`; mantêm juízo de valor os percentuais e `goalsPrevented`.
- **Mais é melhor (23):** `goals_for`, `wins`, `rating`, `goals`, `goalAssist`, `expectedGoals`, `expectedGoalsOnTarget`, `expectedAssists`, `totalShots`, `totalShotsOnGoal`, `shotsOnGoal`, `passAccuracy`, `keyPass`, `bigChanceCreated`, `bigChanceScored`, `touchesInOppBox`, `duelWon`, `goalsPrevented`, `duelWonPercent`, `groundDuelsPercentage`, `aerialDuelsPercentage`, `dribblesPercentage`, `wonTacklePercent`.
- **Menos é melhor (17 + `errorsLeadToGoal`):** `goals_against`, `goalsConceded`, `losses`, `fouls`, `yellowCards`, `redCards`, `possessionLostCtrl`, `dispossessed`, `challengeLost`, `duelLost`, `aerialLost`, `unsuccessfulTouch`, `errorLeadToAShot`, `errorLeadToAGoal`, `errorsLeadToShot`, `errorsLeadToGoal`, `ownGoals`, `penaltyConceded`.
- **Neutra:** todas as demais (85 chaves do catálogo), incluindo posse, escanteios, impedimentos, `saves`, `goalkeeperSaves`, `wonTackle`, `interceptionWon`, `accuratePass`, `accuratePasses` e `totalPassToFinalThird`.
- **`duelWon` (duelos ganhos, contagem bruta) passou a neutra** (decisão do usuário de 25/11/2026), como as demais contagens brutas; a linha "Mais é melhor" acima é a de antes dessa decisão e a lista vigente está em `apps/studio/comparison.py`.

#### 9.10.8 Diagnóstico da lista de métricas do Comparador (Parte B, somente leitura) — **corrigido em 25/11/2026 por apelido de leitura; ver 9.10.12**
Cruzei cada chave de `METRICAS_TIME`, `METRICAS_JOGADOR` e `METRICAS_CAMPEONATO` com os dados reais (Série A 2026, Premier League 26/27 e Bundesliga 23/24): **a única divergência é `totalShots` em times e campeonatos**, vazia nos três escopos; os dados trazem a finalização total como `totalShotsOnGoal`. Em jogadores, `totalShots` existe (8/8, 34/34 e 1/1 jogos). As demais (`goals_for`, `goals_against`, `expectedGoals`, `ballPossession`, `cornerKicks`, `goals_total`, `home_goals`, `away_goals`, `rating`, `goals`) têm dados; `expectedGoals` falha só onde o xG não foi coletado (por exemplo, Bundesliga 23/24 em alguns jogos). Efeito: "Finalizações" na lista de métricas do **gráfico** de times e na linha "Finalizações por jogo" de campeonatos fica em branco; na **tabela** aparece normalmente, sob a chave `totalShotsOnGoal`, e no ranking já usei essa chave. **Correção proposta (não aplicada):** trocar `totalShots` por `totalShotsOnGoal` em `METRICAS_TIME` e `METRICAS_CAMPEONATO` (`shared.ts`) e na lista de somas de `competition_game_metrics` (`analysis.py`); alertas já salvos com `totalShots` para times precisariam ser migrados.

#### 9.10.9 Proteção contra "jogo com estatísticas parciais" (decisão 5 de 25/11/2026)
**Regra.** O jogo só conta como "com estatísticas" se o bloco coletado (`event-stats`, período ALL) trouxer as **chaves centrais** `ballPossession` (posse) e `totalShotsOnGoal` (finalizações), **com valor nos dois lados**. Nenhuma das duas é uma contagem que a fonte omita por ser zero (ambas existem em todo jogo com bloco completo), então a falta delas indica um bloco **parcial**. Três casos (`stats_status` em `apps/studio/zeros.py`): **completo** (preenche zero nas contagens validadas ausentes), **parcial** (tem bloco, mas sem alguma chave central: **não** preenche zero; as chaves que existem valem como antes) e **sem** (nenhum bloco coletado: fora, como antes).

Por liga/temporada (9.393 jogos encerrados; banco inteiro; só leitura). Linhas sem parcial (todas completas ou sem estatística) foram omitidas, exceto o total:

| Campeonato (temporada) | Completos | Parciais | Sem estatísticas |
|---|---:|---:|---:|
| 3. Liga (23/24) | 379 | 1 | 0 |
| 3. Liga (25/26) | 376 | 4 | 0 |
| Brasileirão Série C (2026) | 208 | 8 | 0 |
| **Brasileirão Série D (2026)** | 104 | **506** | 0 |
| Champions League (26/27) | 115 | 4 | 52 |
| Conference League (26/27) | 138 | 47 | 127 |
| Copa del Rey (26/27) | 16 | 61 | 0 |
| Copa do Brasil (2026) | 72 | 82 | 0 |
| Coupe de France (26/27) | 0 | 5 | 85 |
| Europa League (26/27) | 75 | 76 | 1 |
| FA Cup (26/27) | 8 | 19 | 339 |
| Paranaense 2ª Divisão (2026) | 0 | 3 | 56 |
| Segunda Liga (26/27) | 89 | 5 | 2 |
| Taça de Portugal (26/27) | 1 | 1 | 128 |
| **Todas as demais (38 recortes: Série A/B 2026, Premier League, Bundesliga etc.)** | 5.809 | 0 | 391 |
| **TOTAL** | **7.390** | **822** | **1.181** |

(O total "sem" soma jogos sem nenhuma estatística coletada; por exemplo, Brasileirão Série A 2025 tem 230 sem estatísticas.) **Efeito da proteção:** 822 jogos (8,8%) deixam de receber zero; sem ela, o bloco parcial da Série D (mediana de 6 chaves) teria zerado cartões, faltas e impedimentos que a fonte simplesmente não coletou. Nas ligas principais (Série A/B 2026, Premier League, LaLiga, Bundesliga, Serie A, Ligue 1) **não há nenhum jogo parcial**, então os números já corrigidos nelas não mudam. Cautela: a regra é conservadora; alguns jogos da Europa/Conference League têm bloco grande (43 chaves) mas sem as chaves centrais nos dois lados e também ficam como parciais.

A proteção vale para os **times** (jogo completo). **Jogadores** continuam a exigir `minutesPlayed` e minutos > 0 na própria linha (a coleta de jogadores é outra e traz o bloco do jogador inteiro).

#### 9.10.10 Amarelos: 66 jogos em que a estatística é maior que os eventos (só leitura, causa não corrigida)
Série A 2026, 706 lados-jogo com a chave `yellowCards` e eventos coletados: 640 (90,7%) batem com a contagem de `MatchEvent` de cartão amarelo; **66 divergem, todos com a estatística MAIOR** (62 por +1, 4 por +2; em 62 jogos). Nunca é menor. Em 25 deles o lado também tem cartão vermelho nos eventos (poderia ser o 2º amarelo, que a fonte conta na estatística mas registra só como vermelho), e em 41 não há vermelho, o que descarta essa explicação como causa única. A hipótese mais provável é **cartão que o feed de incidentes não registra** (banco/comissão técnica, ou incidente perdido na coleta); não foi possível confirmar com os dados do banco. **Impacto na regra "ausente = 0":** nenhum, porque os 14 casos de chave ausente têm 0 eventos; a estatística do time continua sendo a fonte usada (é a mais completa). Registrar; não corrigido.

#### 9.10.11 Regra de contagem ausente = 0 nas telas públicas de perfil (decisão 4)
`apps/catalog/profiles.py` (`ProfileView`) agora aplica `fill_team` (times, com a carga em lote `load_event_stats`) e `fill_player` (jogadores) **só às métricas validadas**, com a mesma regra de jogo completo e de linha com `minutesPlayed` e minutos > 0. Árbitros não mudam. Nenhuma escrita no banco. Antes e depois (grupo temporada; só as métricas validadas mudam, e conferi que **nenhuma métrica fora da lista mudou**: 0 em todos os perfis abaixo):

| Perfil (recorte) | Métrica | Antes (n, média) | Depois (n, média) |
|---|---|---|---|
| Red Bull Bragantino (Série A 2026) | cartões vermelhos | 7 jogos, 0,857 | 36 jogos, 0,167 |
| Red Bull Bragantino | cartões amarelos | 34 jogos, 2,882 | 36 jogos, 2,722 |
| Red Bull Bragantino | erros que levam a gol | 8 jogos, 0,750 | 36 jogos, 0,167 |
| Flamengo (Série A 2026) | cartões vermelhos | 10 jogos, 0,700 | 36 jogos, 0,194 |
| Flamengo | trave | 18 jogos, 1,167 | 36 jogos, 0,583 |
| Palmeiras (Série A 2026) | cartões vermelhos | 11 jogos, 0,455 | 37 jogos, 0,135 |
| Palmeiras | saídas em bola alta | 26 jogos, 1,385 | 37 jogos, 0,973 |
| Florian Kainz (Bundesliga 23/24) | gols | 30 jogos, 0,167 | 33 jogos, 0,152 |
| Florian Kainz | faltas | 32 jogos, 0,594 | 33 jogos, 0,576 |
| Léo Jardim e Fábio (Série A 2026) | todas | sem mudança | sem mudança |

Os dois jogadores da Série A não mudam porque a fonte grava o zero explícito nas linhas de jogadores dessa liga; a omissão aparece em outras ligas (Bundesliga, 2. Bundesliga, LaLiga 2). O teste `test_public_team_profile_uses_the_same_zero_rule` e `test_public_player_profile_zero_rule` cobrem o caso; o teste de perfil de jogador existente passou a esperar `goals = 0` em linha com estatísticas e continua sem nota quando não há.

#### 9.10.12 Apelido `totalShots` de `totalShotsOnGoal` e `duelWon` neutra (decisões 2 e 3)
- **Apelido (só na leitura, nada é gravado nem migrado):** para **times e campeonatos**, a chave exposta é `totalShots` (rótulo "Finalizações") e vem da `totalShotsOnGoal` da fonte (`apps/studio/analysis.py`, `alias_shots` e `canonical_metric`). Pedir `totalShotsOnGoal` também funciona (vira `totalShots`), o que cobre **alertas e estudos salvos** com qualquer das duas chaves, sem migração. Em campeonatos, a soma dos dois times usa a mesma chave. Não há linha duplicada. **Jogadores** têm `totalShots` próprio e não passam pelo apelido. Os caches do Studio passaram à versão 3.
- **`duelWon` (duelos ganhos, contagem bruta) agora é neutra**, como as demais contagens brutas que dependem do estilo de jogo. Os percentuais de duelos continuam "mais é melhor".

### 9.11 Etapa 3 — IMPLEMENTADA (25/11/2026): sequências e cartões de destaque (ideia 4)

**Onde aparece.** (1) **Comparador**, faixa **Destaques · <time>** por perfil, acima da tabela (só para **times**: sequências de gols e resultado não existem para jogadores e campeonatos). (2) **Aba Rankings**, bloco **Destaques da competição** (botão "Ver destaques", carrega sob demanda). Ambos mostram "Dados até DD/MM". Permissão: as mesmas do Comparador e dos Rankings (`studio_compare` + `studio_filters`); nenhuma feature nova.

**Sequências** (`apps/studio/highlights.py`, `team_sequences`; vêm em `profiles[i].sequences` da resposta do Comparador). Calculadas só sobre o **placar** dos jogos encerrados do **recorte do perfil** (mando, adversário, datas, "últimos N" valem), em ordem de data com desempate pela rodada e depois pelo id. Adiado, cancelado, em andamento e jogo sem placar **não entram e não quebram** a sequência. Para cada uma: a **atual** (termina no último jogo; 0 se o último jogo não cumpre) e a **melhor** do recorte (empate de tamanho: a mais recente), com data de início e fim.

| Sequência | Condição (gols marcados `gf`, sofridos `ga`) |
|---|---|
| Invencibilidade | `gf ≥ ga` |
| Vitórias seguidas | `gf > ga` |
| Sem vencer | `gf ≤ ga` |
| Derrotas seguidas | `gf < ga` |
| Sem sofrer gol | `ga = 0` |
| Marcando | `gf ≥ 1` |
| Mais de 2,5 gols | `gf + ga ≥ 3` |

**Cartões da competição** (`POST /api/studio/highlights/`, corpo: `competition` obrigatório, `season`, `last_matches`; sem mando, pois casa/fora já são cartões). Mínimos da tabela 9.0: **5 jogos por time** (5 em casa ou 5 fora no aproveitamento), jogador com 5 jogos e 300 minutos. Cartão sem ninguém elegível mostra o motivo, nunca um número fraco. **Empate mostra todos os empatados.**

| Cartão | Cálculo | Rótulo |
|---|---|---|
| Melhor ataque | maior média de gols marcados por jogo (frações exatas) | melhor |
| Melhor defesa | menor média de gols sofridos por jogo | melhor |
| Mais jogos sem sofrer gol | contagem de jogos com 0 gol sofrido | — |
| Melhor aproveitamento em casa / fora | pontos ÷ (3 × jogos naquele mando) | melhor |
| Maior xG por jogo | média de xG, só entre times com xG em ≥ 70% dos jogos | — |
| Artilheiro | total de gols no recorte (jogador) | — |
| Líder de assistências | total de assistências; ausente = sem dado (não validada) | — |
| Melhor nota média | média da nota, 5 jogos e 300 min | melhor |
| Mais cartões amarelos / vermelhos / mais faltas cometidas | média por jogo, **regra corrigida (ausente = 0 em jogo completo)** | **neutro** ("sem juízo de valor", sem "melhor") |

Observação: "mais cartões" foi dividido em **amarelos** e **vermelhos**, que têm ordens de grandeza muito diferentes.

**Desempenho.** Placar de todos os jogos do recorte em **1 consulta leve** (sem JSON) + os 7 cálculos de Ranking (times: carga em lote compartilhada; jogadores: 3 leituras de uma chave do JSON). Série A 2026 (360 jogos, 20 times, 12 cartões): **14 consultas e 4,1 s a frio, 1 consulta e 0,02 s com cache** (cache de 10 min, chave com o nº de jogos encerrados e a data do último, versão 1). Sem escrita no banco, sem migração, sem dependência nova. As sequências vêm de graça dentro da análise (reaproveitam os jogos já carregados).

**Exemplos reais (Série A 2026, 36 jogos por time na maioria).** Melhor ataque Flamengo 2,056 gols/jogo; melhor defesa Palmeiras 0,784 (37 jogos); jogos sem sofrer gol Palmeiras 16; melhor aproveitamento em casa Flamengo 83,3%, fora Flamengo 64,8%; maior xG Flamengo 1,791; artilheiro Kevin Viveros 21 gols; assistências Josué 11; nota Neymar 7,535 (17 jogos); mais amarelos Santos 3,00/jogo; mais vermelhos Coritiba 0,222/jogo; mais faltas Internacional 16,0/jogo. Flamengo: invencível há 13 jogos (melhor 13), melhor sequência de vitórias 6, marcando há 20 jogos.

**Testes** (`apps/studio/tests_highlights.py`, 16): cada sequência calculada à mão; datas; empate entre blocos de mesmo tamanho (vale o mais recente); adiado e em andamento não quebram nem contam; mesma data desempatada pela rodada (pk invertido de propósito); série vazia, uma só partida e jogo de outro time; liga de 8 times com ataque, defesa, jogos sem sofrer gol (empate de 7 times mostra todos), aproveitamento 100%; mínimo de 5 jogos esconde o cartão; xG abaixo de 70% de cobertura some e passa a aparecer com 71%; amarelos com a regra corrigida (21/14 = 1,5, não 21/7); artilheiros empatados; jogador com 3 jogos fora; assistência; nota; só times têm `sequences`; teto de 30 consultas a frio e 12 com cache; nenhuma escrita no banco.

**Limitações.** (1) As sequências usam o recorte do perfil: com "últimos 20 jogos" a melhor sequência é a dos 20. (2) Sequências existem só para times. (3) Os cartões de gols e aproveitamento usam o placar (todos os jogos encerrados), enquanto xG, cartões e faltas dependem da cobertura de estatísticas do recorte. (4) A primeira carga de um recorte custa cerca de 4 s (rede até o banco); depois vem do cache.

### 9.12 Etapa 4 — IMPLEMENTADA (25/11/2026): relação entre métricas com gráfico de dispersão (ideia 3, seção 9.3)

**Onde aparece.** Comparador, bloco **Relação entre métricas**, depois do gráfico de tendência (times e jogadores; campeonatos não). O usuário escolhe X e Y (para times entram também **Pontos no jogo** e **Saldo de gols**) e o modo: **Um jogo** (cada ponto é um jogo do perfil, um conjunto de pontos e de coeficientes por perfil, uma cor e uma forma de marcador por perfil) ou **Um time (média)** (cada ponto é a média de um time da competição; os perfis escolhidos ficam coloridos, os demais cinza; jogadores só têm "Um jogo"). Endpoint `POST /api/studio/correlation/` (`apps/studio/correlation.py`), com as permissões `studio_compare` e `studio_charts` (nenhuma feature nova). Calcula sob demanda (botão "Calcular relação").

**Cálculos** (Python puro, `apps/studio/stats.py`): Pearson `r`; Spearman = Pearson dos postos médios (empates recebem o posto médio); reta `y = a + b·x`, `b = Σ(x−x̄)(y−ȳ)/Σ(x−x̄)²`; IC95% de Fisher `tanh(atanh(r) ± 1,96·EP)` com `EP = 1/√(n−3)` (Pearson) e `EP = √(1,06/(n−3))` (Spearman); com |r| = 1 o intervalo degenera em [r, r]. **p-valor não é calculado nem mostrado.** Coeficientes saem arredondados a 4 casas.

**Regras.** `n` = pares em que X **e** Y existem; o painel mostra "pares usados de jogos" e quantos foram descartados, com "X em k de n jogos". **n < 10: não calcula**, só o gráfico; **n < 30: aviso "baixa precisão"**; **série constante** (σ = 0 em X ou Y): "—" com a explicação de qual eixo não varia. Aviso quando |Pearson − Spearman| > 0,20 (valores extremos puxando a conta). Sem matriz de todos os pares.

**Dado ausente.** Usa o mesmo caminho do Comparador, então vale a regra corrigida (9.10): contagem validada ausente em jogo com estatísticas completas = 0 e entra no par; taxas, xG, nota e posse ausentes **tiram o jogo do par**, nunca viram zero; jogo sem estatísticas sai das métricas de evento; adiado, cancelado e em andamento ficam fora (só `finished`). Pontos e saldo vêm do placar e existem em todo jogo. No modo "Um time", cada time entra com a média por jogo da métrica se tiver pelo menos 5 jogos com ela (mesmo piso do Ranking); os demais ficam em "descartados". Chave `totalShotsOnGoal` é aceita como `totalShots` (9.10.12).

**Avisos fixos na tela, junto do número:** "Correlação não é causa…"; comparações múltiplas; no modo "Um jogo", que jogos seguidos de um mesmo time não são independentes (o intervalo tende a ser otimista); e, para pares mecânicos (gols × saldo, gols sofridos × saldo, pontos × saldo, pontos × gols, xG × gols), uma nota de **relação mecânica** em destaque. "Dados até DD/MM".

**Desempenho e segurança.** Jogo a jogo: 3 consultas por perfil (Série A 2026: 0,3 s). Entre times: reaproveita a carga em lote em cache da comparação com a liga (4 consultas, 2,6 s a frio com xG; 0,07 s sem xG). Teto nos testes: 20 e 15 consultas; sem escrita no banco; sem migração, dependência ou feature nova.

**Exemplos reais (Flamengo, Série A 2026).** xG × gols marcados, jogo a jogo: n = 36, Pearson 0,377 (0,06 a 0,63), Spearman 0,346 (relação mecânica sinalizada). Saldo × pontos: 0,830 (0,69 a 0,91). Entre os 20 times, xG × gols: 0,716 (0,40 a 0,88; baixa precisão, n = 20). Posse × pontos entre times: 0,674 (0,33 a 0,86).

**Testes** (`tests_correlation.py`, 17), constantes conferidas contra **scipy 1.18** (instalado só numa pasta temporária fora do projeto; scipy NÃO é dependência do projeto): Pearson, Spearman, reta e IC com e sem empates; r = ±1; série constante; n = 9 (não calcula) e n = 10 (calcula); 29 e 30 pares (baixa precisão); valor extremo que faz Pearson e Spearman divergirem; xG ausente (10 pares de 14, constantes do scipy sobre eles); regra de contagem ausente = 0 e taxa nunca zero; jogo em andamento fora; modo entre times; validações; 403 sem permissão; teto de consultas e nenhuma escrita.
