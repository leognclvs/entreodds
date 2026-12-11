# Desenho proposto: rating do time compartilhado entre competições (v1)

> **Proposta. Nada disso foi implementado.** Depende da sua aprovação (pergunta 6 do `RELATORIO_ETAPA_B.md`). Os números citados vêm da Etapa (b).

## 1. Problema

O motor atual estima a força de um time **dentro de cada competição e temporada**, com mínimo de 2 jogos. Em copas cada time joga 1 a 7 vezes por temporada: **87% dos jogos de copa (820 de 942) ficam sem previsão**, e nos mistos a fase de grupos e o mata-mata se misturam. Os dados necessários para prever essas partidas existem: o mesmo time joga a liga doméstica.

## 2. Evidência da Etapa (b)

- Um Elo com rating **compartilhado entre competições** (sem coletar nada novo) prevê as 820 copas sem previsão no v0 com Brier **0,6293** contra 0,6667 do "igual" (Δ −0,0374, IC95 −0,0514 a −0,0228) e os 323 mistos com 0,6402 (Δ −0,0265 ✔).
- Limite de dados: só **18,3%** dos jogos de copa têm os dois times com ≥ 8 jogos de **liga** no banco (365 dias); **46,6%** têm algum time sem nenhum jogo. DFB Pokal: 69% (o banco tem as três divisões alemãs); Copa do Brasil: 28%; FA Cup, Taça de Portugal, Copa del Rey e Coppa Italia: 0%.

## 3. Modelo proposto (v1)

Para cada jogo, gols de casa e de fora ~ Poisson independentes:

```
log λ_casa = μ_c + h_c + ataque[time_casa, t] − defesa[time_fora, t]
log λ_fora = μ_c       + ataque[time_fora, t] − defesa[time_casa, t]
```

- `μ_c`: nível de gols da competição `c` (ancora o total à média da liga, como o Poisson-liga; a Etapa b mostrou que o nível é o que mais pesa nos totais).
- `h_c`: vantagem de mando **por competição**, com shrinkage para o valor global (e fixa em 0 para jogos em campo neutro, ex.: finais).
- `ataque` e `defesa` do **time** (não do time-na-competição): **compartilhados entre competições**. O desvio específico numa competição (ex.: time joga mais fechado em copa) entra como um termo `δ_c` com penalização forte.
- Estimação por **máxima verossimilhança penalizada** (ridge, ou equivalente bayesiano hierárquico): as forças são puxadas para a média da liga **tanto mais forte quanto menos jogos o time tem** (resolve o problema de 2 jogos).
- **Decaimento temporal** exponencial dos jogos (meia-vida a ser escolhida por backtest, só com dados anteriores).
- **Prior da temporada anterior** (e da divisão, para recém-promovidos): o início da temporada parte da força do ano anterior encolhida, com peso decrescente à medida que chegam jogos novos. Exige o **mapa entre temporadas** (por `Team.id`, com a lista de divergências de nomes já extraída).
- **Dixon-Coles** (correção de placares baixos) opcional, para testar na etapa (c).
- **Elo** ao lado, como referência (e talvez como prior do rating inicial).

## 4. Como fica por tipo de competição

| Situação | O que a v1 faz |
|---|---|
| Liga com histórico | Modelo completo; qualidade medida por liga e agrupada |
| Liga com histórico curto (26/27) | Parâmetros globais + ajuste por liga com shrinkage; mostrado ao lado do agrupado (sua regra) |
| Copa/misto, time com jogos em liga do banco | Usa o rating compartilhado + `δ_c` da copa |
| Copa/misto, time **sem histórico algum** (≈47% dos jogos de copa) | **Modelo de gols simples** (nível da competição, mando), marcado **"dados limitados"**; não calcula escanteios, cartões nem finalizações |
| Jogos com nome de time vazio | Fora de escopo |

## 5. Separação por fase

`group_name` só existe em Brasileirão D, Libertadores, Sudamericana, Copa Sul-Sudeste (e em 11% da Série C e 8% do Paulistão A2). Nessas, a fase é um **efeito por competição-fase** (nível de gols e mando), compartilhando o rating dos times. Nas demais, não há campo de fase; só dá para usar a data.

## 6. Como será avaliado (mesmo backtest)

- Walk-forward, só passado, com **cobertura** ao lado das métricas.
- Mínimo de jogos 2, 4, 6 e 8 **com** shrinkage e prior (para não "ganhar" prevendo menos jogos).
- Contra: v0, v0-corrigida, Poisson-liga, Elo, frequência.
- **Meta proposta:** Brier/RPS do 1X2 melhores que o Elo com IC sem incluir zero; Over 2,5 e placar melhores que o Poisson-liga.
- Hiperparâmetros (penalização, meia-vida, peso do prior, `δ_c`) escolhidos **online** (só passado). Sugestão: reservar um **conjunto de teste lacrado** (últimas semanas de 26/27 e 2026) que nenhuma decisão de desenho veja.

## 7. Riscos

- **Sobreajuste do desenho** aos mesmos dados (as correções da Etapa b foram desenhadas vendo-os): mitigado pelo teste lacrado.
- **Identidade de time:** 13 nomes divergentes e 1 time duplicado ("Athletic Club"); usar `Team.id` e o mapa em arquivo (sem tocar no banco).
- **Rating de copa deslocado** (times jogam diferente): o termo `δ_c` precisa de dados que só existem em poucas copas.
- **Custo de estimação:** o ajuste conjunto de ~1.300 times é leve (otimização convexa), mas deve ser calculado **fora do request** e cacheado.
