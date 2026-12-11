# Etapa (d) — cartoes: resultados (DESENVOLVIMENTO, sem confirmação)

Jogos de teste: **n = 5196** (blocos O1..O4, 2025-08-01 a antes de 2026-12-01); só competições-temporadas com cobertura ≥ 90% e jogos com dado.

## 1. Todos os modelos (referência: B1_liga_NB; Δ negativo = melhor; ✔ IC inteiro < 0, ✘ IC inteiro > 0, ~ IC contém 0)

| modelo | log score total | RPS total | Brier Over 3.5 | log loss Over 3.5 | log score por time | Δ log score total vs ref [IC95] | Δ Brier Over 3.5 vs ref [IC95] |
|---|---|---|---|---|---|---|---|
| B3_frequencia | 2.2310 | 1.2258 | 0.2200 | 0.6313 | 1.7634 | +0.0473 [+0.0383; +0.0567] ✘ | +0.0010 [+0.0004; +0.0017] ✘ |
| B1_liga_Poisson | 2.1839 | 1.2220 | 0.2192 | 0.6292 | 1.7396 | +0.0002 [-0.0001; +0.0005] ~ | +0.0002 [+0.0001; +0.0002] ✘ |
| B1_liga_NB | 2.1837 | 1.2218 | 0.2190 | 0.6288 | 1.7396 | (referência) | (referência) |
| B2_liga_decaida365_NB | 2.1836 | 1.2217 | 0.2189 | 0.6286 | 1.7395 | -0.0001 [-0.0007; +0.0005] ~ | -0.0001 [-0.0003; +0.0001] ~ |
| L0_liga | 2.1822 | 1.2202 | 0.2187 | 0.6282 | 1.7397 | -0.0015 [-0.0040; +0.0011] ~ | -0.0003 [-0.0012; +0.0006] ~ |
| L1_time | 2.1807 | 1.2178 | 0.2181 | 0.6268 | 1.7372 | -0.0030 [-0.0058; -0.0000] ✔ | -0.0009 [-0.0019; +0.0001] ~ |
| L2_time_rival | 2.1774 | 1.2137 | 0.2174 | 0.6250 | 1.7346 | -0.0063 [-0.0095; -0.0030] ✔ | -0.0016 [-0.0027; -0.0005] ✔ |
| L3_time_rival_arbitro | 2.1736 | 1.2092 | 0.2168 | 0.6238 | 1.7328 | -0.0101 [-0.0148; -0.0057] ✔ | -0.0022 [-0.0037; -0.0008] ✔ |
| L0_liga__Poisson | 2.1825 | 1.2204 | 0.2189 | 0.6286 | 1.7397 | -0.0012 [-0.0038; +0.0014] ~ | -0.0001 [-0.0011; +0.0007] ~ |
| L1_time__Poisson | 2.1807 | 1.2178 | 0.2181 | 0.6269 | 1.7372 | -0.0030 [-0.0059; -0.0001] ✔ | -0.0009 [-0.0018; +0.0001] ~ |
| L2_time_rival__Poisson | 2.1774 | 1.2137 | 0.2174 | 0.6250 | 1.7346 | -0.0063 [-0.0095; -0.0030] ✔ | -0.0016 [-0.0027; -0.0005] ✔ |
| L3_time_rival_arbitro__Poisson | 2.1736 | 1.2092 | 0.2168 | 0.6238 | 1.7328 | -0.0101 [-0.0148; -0.0057] ✔ | -0.0022 [-0.0037; -0.0008] ✔ |

## 2. Escada de ablação (regra pré-registrada: o degrau ganha o lugar se o Δ do log score do total contra o degrau anterior tem IC95 inteiro < 0)

| degrau | Δ log score total vs degrau anterior [IC95] | Δ vs L0 (informativo, fora da regra) [IC95] | Δ vs B1_liga_NB [IC95] | veredito da regra |
|---|---|---|---|---|
| L0_liga | (base da escada) | (base) | -0.0015 [-0.0040; +0.0011] ~ | — |
| L1_time | -0.0015 [-0.0031; +0.0002] ~ | -0.0015 [-0.0031; +0.0002] ~ | -0.0030 [-0.0058; -0.0000] ✔ | não ganha (IC contém 0 ou é pior) |
| L2_time_rival | -0.0033 [-0.0050; -0.0017] ✔ | -0.0048 [-0.0071; -0.0026] ✔ | -0.0063 [-0.0095; -0.0030] ✔ | GANHA o lugar |
| L3_time_rival_arbitro | -0.0038 [-0.0068; -0.0007] ✔ | -0.0085 [-0.0125; -0.0046] ✔ | -0.0101 [-0.0148; -0.0057] ✔ | GANHA o lugar |

**Último degrau da cadeia ininterrupta: L0_liga.**

## 3. Por linha Over/Under (L0_liga e frequência contra B1_liga_NB)

| linha | modelo | Brier modelo | Brier ref | ΔBrier [IC95] | Δ log loss [IC95] |
|---|---|---|---|---|---|
| 2.5 | L0_liga | 0.1470 | 0.1471 | -0.0000 [-0.0006; +0.0005] ~ | -0.0001 [-0.0019; +0.0016] ~ |
| 2.5 | L3_time_rival_arbitro | 0.1466 | 0.1471 | -0.0005 [-0.0014; +0.0004] ~ | -0.0016 [-0.0045; +0.0014] ~ |
| 2.5 | B3_frequencia | 0.1475 | 0.1471 | +0.0005 [-0.0001; +0.0011] ~ | +0.0015 [-0.0006; +0.0037] ~ |
| 3.5 | L0_liga | 0.2187 | 0.2190 | -0.0003 [-0.0012; +0.0006] ~ | -0.0006 [-0.0026; +0.0014] ~ |
| 3.5 | L3_time_rival_arbitro | 0.2168 | 0.2190 | -0.0022 [-0.0037; -0.0008] ✔ | -0.0051 [-0.0085; -0.0018] ✔ |
| 3.5 | B3_frequencia | 0.2200 | 0.2190 | +0.0010 [+0.0004; +0.0017] ✘ | +0.0025 [+0.0009; +0.0040] ✘ |
| 4.5 | L0_liga | 0.2405 | 0.2410 | -0.0005 [-0.0014; +0.0004] ~ | -0.0007 [-0.0027; +0.0013] ~ |
| 4.5 | L3_time_rival_arbitro | 0.2378 | 0.2410 | -0.0033 [-0.0049; -0.0016] ✔ | -0.0066 [-0.0100; -0.0030] ✔ |
| 4.5 | B3_frequencia | 0.2418 | 0.2410 | +0.0008 [+0.0000; +0.0015] ✘ | +0.0016 [+0.0000; +0.0031] ✘ |
| 5.5 | L0_liga | 0.2086 | 0.2090 | -0.0004 [-0.0011; +0.0002] ~ | -0.0011 [-0.0027; +0.0006] ~ |
| 5.5 | L3_time_rival_arbitro | 0.2060 | 0.2090 | -0.0031 [-0.0045; -0.0016] ✔ | -0.0072 [-0.0107; -0.0038] ✔ |
| 5.5 | B3_frequencia | 0.2098 | 0.2090 | +0.0008 [+0.0001; +0.0014] ✘ | +0.0021 [+0.0005; +0.0038] ✘ |

## 4. Por bloco temporal (contra B1_liga_NB)

| grupo | modelo | n | amostra | Δ log score total [IC95] | Δ Brier Over 3.5 [IC95] |
|---|---|---|---|---|---|
| O1 | L0_liga | 768 | publicavel | +0.0031 [-0.0047; +0.0117] ~ | +0.0008 [-0.0012; +0.0031] ~ |
| O1 | L3_time_rival_arbitro | 768 | publicavel | -0.0124 [-0.0289; +0.0034] ~ | -0.0020 [-0.0064; +0.0024] ~ |
| O2 | L0_liga | 1877 | publicavel | +0.0001 [-0.0023; +0.0026] ~ | +0.0002 [-0.0004; +0.0008] ~ |
| O2 | L3_time_rival_arbitro | 1877 | publicavel | -0.0080 [-0.0157; -0.0002] ✔ | -0.0022 [-0.0047; +0.0004] ~ |
| O3 | L0_liga | 1608 | publicavel | -0.0086 [-0.0141; -0.0031] ✔ | -0.0024 [-0.0046; -0.0002] ✔ |
| O3 | L3_time_rival_arbitro | 1608 | publicavel | -0.0161 [-0.0230; -0.0089] ✔ | -0.0041 [-0.0068; -0.0015] ✔ |
| O4 | L0_liga | 943 | publicavel | +0.0035 [-0.0020; +0.0092] ~ | +0.0014 [-0.0007; +0.0035] ~ |
| O4 | L3_time_rival_arbitro | 943 | publicavel | -0.0018 [-0.0104; +0.0061] ~ | +0.0007 [-0.0025; +0.0038] ~ |

## 5. Por tipo de competição (contra B1_liga_NB)

| grupo | modelo | n | amostra | Δ log score total [IC95] | Δ Brier Over 3.5 [IC95] |
|---|---|---|---|---|---|
| liga | L0_liga | 3336 | publicavel | -0.0010 [-0.0038; +0.0017] ~ | -0.0003 [-0.0014; +0.0008] ~ |
| liga | L3_time_rival_arbitro | 3336 | publicavel | -0.0105 [-0.0163; -0.0048] ✔ | -0.0025 [-0.0045; -0.0005] ✔ |
| misto | L0_liga | 1511 | publicavel | +0.0007 [-0.0045; +0.0057] ~ | +0.0005 [-0.0009; +0.0021] ~ |
| misto | L3_time_rival_arbitro | 1511 | publicavel | -0.0052 [-0.0127; +0.0021] ~ | -0.0002 [-0.0023; +0.0018] ~ |
| copa | L0_liga | 349 | publicavel | -0.0159 [-0.0320; -0.0007] ✔ | -0.0041 [-0.0090; +0.0009] ~ |
| copa | L3_time_rival_arbitro | 349 | publicavel | -0.0265 [-0.0474; -0.0058] ✔ | -0.0080 [-0.0149; -0.0016] ✔ |

## 6. Por histórico dos times (jogos anteriores com dado do time com MENOS jogos) (contra B1_liga_NB)

| grupo | modelo | n | amostra | Δ log score total [IC95] | Δ Brier Over 3.5 [IC95] |
|---|---|---|---|---|---|
| 0 jogos | L0_liga | 356 | publicavel | -0.0263 [-0.0484; -0.0041] ✔ | -0.0096 [-0.0169; -0.0026] ✔ |
| 0 jogos | L3_time_rival_arbitro | 356 | publicavel | -0.0316 [-0.0542; -0.0090] ✔ | -0.0098 [-0.0171; -0.0030] ✔ |
| 1 a 3 jogos | L0_liga | 884 | publicavel | +0.0029 [-0.0058; +0.0120] ~ | +0.0023 [-0.0009; +0.0058] ~ |
| 1 a 3 jogos | L3_time_rival_arbitro | 884 | publicavel | +0.0023 [-0.0081; +0.0131] ~ | +0.0027 [-0.0008; +0.0065] ~ |
| 4 ou mais | L0_liga | 3956 | publicavel | -0.0003 [-0.0020; +0.0015] ~ | -0.0000 [-0.0006; +0.0006] ~ |
| 4 ou mais | L3_time_rival_arbitro | 3956 | publicavel | -0.0109 [-0.0162; -0.0058] ✔ | -0.0026 [-0.0043; -0.0010] ✔ |

## 7. Por árbitro conhecido (contra B1_liga_NB)

| grupo | modelo | n | amostra | Δ log score total [IC95] | Δ Brier Over 3.5 [IC95] |
|---|---|---|---|---|---|
| árbitro conhecido | L0_liga | 3763 | publicavel | -0.0028 [-0.0056; +0.0003] ~ | -0.0007 [-0.0018; +0.0006] ~ |
| árbitro conhecido | L3_time_rival_arbitro | 3763 | publicavel | -0.0120 [-0.0180; -0.0062] ✔ | -0.0026 [-0.0046; -0.0007] ✔ |
| árbitro desconhecido | L0_liga | 1433 | publicavel | +0.0019 [-0.0023; +0.0066] ~ | +0.0006 [-0.0005; +0.0019] ~ |
| árbitro desconhecido | L3_time_rival_arbitro | 1433 | publicavel | -0.0050 [-0.0109; +0.0015] ~ | -0.0011 [-0.0027; +0.0005] ~ |

## 8. Calibração da linha 3.5 (ECE; média prevista; frequência observada)

| modelo | ECE | prob. média | observado |
|---|---|---|---|
| B1_liga_NB | 0.0118 | 0.666 | 0.655 |
| B3_frequencia | 0.0159 | 0.667 | 0.655 |
| L0_liga | 0.0110 | 0.655 | 0.655 |

## 9. Hiperparâmetros escolhidos por bloco (só com o bloco anterior)

| degrau | bloco | meia-vida (dias) | λ time | λ árbitro | n seleção |
|---|---|---|---|---|---|
| L0_liga | O1 | 180.0 | 8.0 | — | 439 |
| L0_liga | O2 | 180.0 | 8.0 | — | 768 |
| L0_liga | O3 | 180.0 | 8.0 | — | 1877 |
| L0_liga | O4 | 180.0 | 8.0 | — | 1608 |
| L1_time | O1 | 180.0 | 100.0 | — | 439 |
| L1_time | O2 | 540.0 | 100.0 | — | 768 |
| L1_time | O3 | 180.0 | 100.0 | — | 1877 |
| L1_time | O4 | 180.0 | 100.0 | — | 1608 |
| L2_time_rival | O1 | 540.0 | 100.0 | — | 439 |
| L2_time_rival | O2 | 180.0 | 100.0 | — | 768 |
| L2_time_rival | O3 | 180.0 | 100.0 | — | 1877 |
| L2_time_rival | O4 | 180.0 | 100.0 | — | 1608 |
| L3_time_rival_arbitro | O1 | 1500.0 | 100.0 | 80.0 | 439 |
| L3_time_rival_arbitro | O2 | 180.0 | 100.0 | 20.0 | 768 |
| L3_time_rival_arbitro | O3 | 180.0 | 100.0 | 80.0 | 1877 |
| L3_time_rival_arbitro | O4 | 180.0 | 100.0 | 80.0 | 1608 |

## 9b. Sensibilidade à grade (diagnóstico: TODOS os pontos da grade, sem seleção; Δ do log score médio do total contra B1_liga_NB; negativo = melhor)

| degrau | pontos | mínimo | mediana | máximo | pontos melhores que B1 |
|---|---|---|---|---|---|
| L0_liga | 4 | -0.0015 | -0.0008 | -0.0005 | 4 de 4 |
| L1_time | 12 | -0.0031 | +0.0039 | +0.0281 | 6 de 12 |
| L2_time_rival | 12 | -0.0065 | +0.0069 | +0.0574 | 6 de 12 |
| L3_time_rival_arbitro | 36 | -0.0109 | +0.0104 | +0.0623 | 12 de 36 |

## 10. Dispersão (B1, média dos reajustes): 1/k do total = 0.005; 1/k por time = 0.005 (0,005 = piso, equivale a Poisson; valores negativos brutos foram cortados no piso).
