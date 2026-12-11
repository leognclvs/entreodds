# Etapa (d) — cartoes: resultados (DESENVOLVIMENTO, sem confirmação)

Jogos de teste: **n = 5196** (blocos O1..O4, 2025-08-01 a antes de 2026-12-01); só competições-temporadas com cobertura ≥ 90% e jogos com dado.

## 1. Todos os modelos (referência: B1_liga_NB; Δ negativo = melhor; ✔ IC inteiro < 0, ✘ IC inteiro > 0, ~ IC contém 0)

| modelo | log score total | RPS total | Brier Over 3.5 | log loss Over 3.5 | log score por time | Δ log score total vs ref [IC95] | Δ Brier Over 3.5 vs ref [IC95] |
|---|---|---|---|---|---|---|---|
| B3_frequencia | 2.2310 | 1.2258 | 0.2200 | 0.6313 | 1.7634 | +0.0473 [+0.0383; +0.0567] ✘ | +0.0010 [+0.0004; +0.0017] ✘ |
| B1_liga_Poisson | 2.1839 | 1.2220 | 0.2192 | 0.6292 | 1.7396 | +0.0002 [-0.0001; +0.0005] ~ | +0.0002 [+0.0001; +0.0002] ✘ |
| B1_liga_NB | 2.1837 | 1.2218 | 0.2190 | 0.6288 | 1.7396 | (referência) | (referência) |
| B2_liga_decaida365_NB | 2.1836 | 1.2217 | 0.2189 | 0.6286 | 1.7395 | -0.0001 [-0.0007; +0.0005] ~ | -0.0001 [-0.0003; +0.0001] ~ |
| L0_liga | 2.1833 | 1.2213 | 0.2188 | 0.6285 | 1.7391 | -0.0004 [-0.0024; +0.0014] ~ | -0.0002 [-0.0008; +0.0004] ~ |
| L1_time | 2.1818 | 1.2189 | 0.2182 | 0.6270 | 1.7369 | -0.0019 [-0.0042; +0.0004] ~ | -0.0008 [-0.0015; +0.0000] ~ |
| L2_time_rival | 2.1783 | 1.2146 | 0.2175 | 0.6252 | 1.7340 | -0.0054 [-0.0082; -0.0025] ✔ | -0.0015 [-0.0023; -0.0006] ✔ |
| L3_time_rival_arbitro | 2.1746 | 1.2102 | 0.2169 | 0.6239 | 1.7322 | -0.0090 [-0.0133; -0.0050] ✔ | -0.0021 [-0.0034; -0.0008] ✔ |
| L0_liga__Poisson | 2.1836 | 1.2215 | 0.2190 | 0.6289 | 1.7391 | -0.0001 [-0.0019; +0.0018] ~ | +0.0000 [-0.0005; +0.0006] ~ |
| L1_time__Poisson | 2.1818 | 1.2190 | 0.2183 | 0.6272 | 1.7369 | -0.0019 [-0.0042; +0.0005] ~ | -0.0007 [-0.0014; +0.0001] ~ |
| L2_time_rival__Poisson | 2.1783 | 1.2146 | 0.2175 | 0.6252 | 1.7340 | -0.0054 [-0.0082; -0.0025] ✔ | -0.0015 [-0.0023; -0.0006] ✔ |
| L3_time_rival_arbitro__Poisson | 2.1746 | 1.2102 | 0.2169 | 0.6239 | 1.7322 | -0.0090 [-0.0133; -0.0050] ✔ | -0.0021 [-0.0034; -0.0008] ✔ |

## 2. Escada de ablação (regra pré-registrada: o degrau ganha o lugar se o Δ do log score do total contra o degrau anterior tem IC95 inteiro < 0)

| degrau | Δ log score total vs degrau anterior [IC95] | Δ vs L0 (informativo, fora da regra) [IC95] | Δ vs B1_liga_NB [IC95] | veredito da regra |
|---|---|---|---|---|
| L0_liga | (base da escada) | (base) | -0.0004 [-0.0024; +0.0014] ~ | — |
| L1_time | -0.0014 [-0.0030; +0.0001] ~ | -0.0014 [-0.0030; +0.0001] ~ | -0.0019 [-0.0042; +0.0004] ~ | não ganha (IC contém 0 ou é pior) |
| L2_time_rival | -0.0035 [-0.0053; -0.0018] ✔ | -0.0050 [-0.0072; -0.0027] ✔ | -0.0054 [-0.0082; -0.0025] ✔ | GANHA o lugar |
| L3_time_rival_arbitro | -0.0037 [-0.0067; -0.0006] ✔ | -0.0086 [-0.0125; -0.0047] ✔ | -0.0090 [-0.0133; -0.0050] ✔ | GANHA o lugar |

**Último degrau da cadeia ininterrupta: L0_liga.**

## 3. Por linha Over/Under (L0_liga e frequência contra B1_liga_NB)

| linha | modelo | Brier modelo | Brier ref | ΔBrier [IC95] | Δ log loss [IC95] |
|---|---|---|---|---|---|
| 2.5 | L0_liga | 0.1470 | 0.1471 | -0.0001 [-0.0004; +0.0003] ~ | -0.0005 [-0.0017; +0.0007] ~ |
| 2.5 | L3_time_rival_arbitro | 0.1465 | 0.1471 | -0.0005 [-0.0013; +0.0003] ~ | -0.0020 [-0.0047; +0.0008] ~ |
| 2.5 | B3_frequencia | 0.1475 | 0.1471 | +0.0005 [-0.0001; +0.0011] ~ | +0.0015 [-0.0006; +0.0037] ~ |
| 3.5 | L0_liga | 0.2188 | 0.2190 | -0.0002 [-0.0008; +0.0004] ~ | -0.0004 [-0.0017; +0.0010] ~ |
| 3.5 | L3_time_rival_arbitro | 0.2169 | 0.2190 | -0.0021 [-0.0034; -0.0008] ✔ | -0.0049 [-0.0079; -0.0020] ✔ |
| 3.5 | B3_frequencia | 0.2200 | 0.2190 | +0.0010 [+0.0004; +0.0017] ✘ | +0.0025 [+0.0009; +0.0040] ✘ |
| 4.5 | L0_liga | 0.2407 | 0.2410 | -0.0003 [-0.0010; +0.0003] ~ | -0.0005 [-0.0019; +0.0008] ~ |
| 4.5 | L3_time_rival_arbitro | 0.2379 | 0.2410 | -0.0031 [-0.0047; -0.0015] ✔ | -0.0064 [-0.0097; -0.0030] ✔ |
| 4.5 | B3_frequencia | 0.2418 | 0.2410 | +0.0008 [+0.0000; +0.0015] ✘ | +0.0016 [+0.0000; +0.0031] ✘ |
| 5.5 | L0_liga | 0.2091 | 0.2090 | +0.0001 [-0.0004; +0.0006] ~ | +0.0004 [-0.0009; +0.0018] ~ |
| 5.5 | L3_time_rival_arbitro | 0.2064 | 0.2090 | -0.0026 [-0.0040; -0.0012] ✔ | -0.0059 [-0.0091; -0.0026] ✔ |
| 5.5 | B3_frequencia | 0.2098 | 0.2090 | +0.0008 [+0.0001; +0.0014] ✘ | +0.0021 [+0.0005; +0.0038] ✘ |

## 4. Por bloco temporal (contra B1_liga_NB)

| grupo | modelo | n | amostra | Δ log score total [IC95] | Δ Brier Over 3.5 [IC95] |
|---|---|---|---|---|---|
| O1 | L0_liga | 768 | publicavel | +0.0031 [-0.0047; +0.0117] ~ | +0.0008 [-0.0012; +0.0031] ~ |
| O1 | L3_time_rival_arbitro | 768 | publicavel | -0.0124 [-0.0289; +0.0034] ~ | -0.0020 [-0.0064; +0.0024] ~ |
| O2 | L0_liga | 1877 | publicavel | -0.0014 [-0.0030; +0.0002] ~ | -0.0003 [-0.0007; +0.0002] ~ |
| O2 | L3_time_rival_arbitro | 1877 | publicavel | -0.0093 [-0.0167; -0.0015] ✔ | -0.0027 [-0.0050; -0.0001] ✔ |
| O3 | L0_liga | 1608 | publicavel | -0.0033 [-0.0058; -0.0007] ✔ | -0.0014 [-0.0023; -0.0004] ✔ |
| O3 | L3_time_rival_arbitro | 1608 | publicavel | -0.0114 [-0.0165; -0.0062] ✔ | -0.0032 [-0.0049; -0.0014] ✔ |
| O4 | L0_liga | 943 | publicavel | +0.0035 [-0.0020; +0.0092] ~ | +0.0014 [-0.0007; +0.0035] ~ |
| O4 | L3_time_rival_arbitro | 943 | publicavel | -0.0018 [-0.0104; +0.0061] ~ | +0.0007 [-0.0025; +0.0038] ~ |

## 5. Por tipo de competição (contra B1_liga_NB)

| grupo | modelo | n | amostra | Δ log score total [IC95] | Δ Brier Over 3.5 [IC95] |
|---|---|---|---|---|---|
| liga | L0_liga | 3336 | publicavel | -0.0011 [-0.0028; +0.0005] ~ | -0.0004 [-0.0010; +0.0001] ~ |
| liga | L3_time_rival_arbitro | 3336 | publicavel | -0.0108 [-0.0161; -0.0054] ✔ | -0.0027 [-0.0044; -0.0009] ✔ |
| misto | L0_liga | 1511 | publicavel | +0.0009 [-0.0038; +0.0057] ~ | +0.0004 [-0.0010; +0.0019] ~ |
| misto | L3_time_rival_arbitro | 1511 | publicavel | -0.0050 [-0.0123; +0.0021] ~ | -0.0005 [-0.0025; +0.0016] ~ |
| copa | L0_liga | 349 | publicavel | +0.0004 [-0.0096; +0.0102] ~ | -0.0000 [-0.0034; +0.0031] ~ |
| copa | L3_time_rival_arbitro | 349 | publicavel | -0.0102 [-0.0286; +0.0075] ~ | -0.0041 [-0.0099; +0.0013] ~ |

## 6. Por histórico dos times (jogos anteriores com dado do time com MENOS jogos) (contra B1_liga_NB)

| grupo | modelo | n | amostra | Δ log score total [IC95] | Δ Brier Over 3.5 [IC95] |
|---|---|---|---|---|---|
| 0 jogos | L0_liga | 356 | publicavel | -0.0104 [-0.0234; +0.0028] ~ | -0.0034 [-0.0073; +0.0004] ~ |
| 0 jogos | L3_time_rival_arbitro | 356 | publicavel | -0.0145 [-0.0300; +0.0018] ~ | -0.0034 [-0.0078; +0.0008] ~ |
| 1 a 3 jogos | L0_liga | 884 | publicavel | +0.0018 [-0.0048; +0.0080] ~ | +0.0005 [-0.0016; +0.0025] ~ |
| 1 a 3 jogos | L3_time_rival_arbitro | 884 | publicavel | +0.0011 [-0.0083; +0.0101] ~ | +0.0008 [-0.0018; +0.0035] ~ |
| 4 ou mais | L0_liga | 3956 | publicavel | -0.0000 [-0.0016; +0.0016] ~ | -0.0000 [-0.0005; +0.0005] ~ |
| 4 ou mais | L3_time_rival_arbitro | 3956 | publicavel | -0.0108 [-0.0160; -0.0059] ✔ | -0.0027 [-0.0043; -0.0011] ✔ |

## 7. Por árbitro conhecido (contra B1_liga_NB)

| grupo | modelo | n | amostra | Δ log score total [IC95] | Δ Brier Over 3.5 [IC95] |
|---|---|---|---|---|---|
| árbitro conhecido | L0_liga | 3763 | publicavel | -0.0013 [-0.0032; +0.0008] ~ | -0.0004 [-0.0011; +0.0003] ~ |
| árbitro conhecido | L3_time_rival_arbitro | 3763 | publicavel | -0.0103 [-0.0158; -0.0051] ✔ | -0.0024 [-0.0041; -0.0006] ✔ |
| árbitro desconhecido | L0_liga | 1433 | publicavel | +0.0017 [-0.0021; +0.0057] ~ | +0.0005 [-0.0004; +0.0015] ~ |
| árbitro desconhecido | L3_time_rival_arbitro | 1433 | publicavel | -0.0057 [-0.0115; +0.0005] ~ | -0.0014 [-0.0028; +0.0001] ~ |

## 8. Calibração da linha 3.5 (ECE; média prevista; frequência observada)

| modelo | ECE | prob. média | observado |
|---|---|---|---|
| B1_liga_NB | 0.0118 | 0.666 | 0.655 |
| B3_frequencia | 0.0159 | 0.667 | 0.655 |
| L0_liga | 0.0107 | 0.661 | 0.655 |

## 9. Hiperparâmetros escolhidos por bloco (só com o bloco anterior)

| degrau | bloco | λ competição | meia-vida (dias) | λ time | λ árbitro | n seleção |
|---|---|---|---|---|---|---|
| L0_liga | O1 | 5.0 | 180.0 | 8.0 | — | 439 |
| L0_liga | O2 | 100.0 | 180.0 | 8.0 | — | 768 |
| L0_liga | O3 | 100.0 | 180.0 | 8.0 | — | 1877 |
| L0_liga | O4 | 5.0 | 180.0 | 8.0 | — | 1608 |
| L1_time | O1 | 5.0 | 180.0 | 300.0 | — | 439 |
| L1_time | O2 | 100.0 | 540.0 | 100.0 | — | 768 |
| L1_time | O3 | 100.0 | 180.0 | 100.0 | — | 1877 |
| L1_time | O4 | 5.0 | 180.0 | 100.0 | — | 1608 |
| L2_time_rival | O1 | 5.0 | 540.0 | 100.0 | — | 439 |
| L2_time_rival | O2 | 100.0 | 180.0 | 100.0 | — | 768 |
| L2_time_rival | O3 | 100.0 | 180.0 | 100.0 | — | 1877 |
| L2_time_rival | O4 | 5.0 | 180.0 | 100.0 | — | 1608 |
| L3_time_rival_arbitro | O1 | 5.0 | 1500.0 | 100.0 | 80.0 | 439 |
| L3_time_rival_arbitro | O2 | 100.0 | 180.0 | 100.0 | 20.0 | 768 |
| L3_time_rival_arbitro | O3 | 100.0 | 180.0 | 100.0 | 80.0 | 1877 |
| L3_time_rival_arbitro | O4 | 5.0 | 180.0 | 100.0 | 80.0 | 1608 |

## 9b. Sensibilidade à grade (diagnóstico: TODOS os pontos da grade, sem seleção; Δ do log score médio do total contra B1_liga_NB; negativo = melhor)

| degrau | pontos | mínimo | mediana | máximo | pontos melhores que B1 |
|---|---|---|---|---|---|
| L0_liga | 12 | -0.0026 | -0.0013 | -0.0005 | 12 de 12 |
| L1_time | 45 | -0.0042 | -0.0014 | +0.0281 | 27 de 45 |
| L2_time_rival | 45 | -0.0076 | -0.0033 | +0.0574 | 27 de 45 |
| L3_time_rival_arbitro | 180 | -0.0120 | +0.0080 | +0.0623 | 81 de 180 |

## 10. Dispersão (B1, média dos reajustes): 1/k do total = 0.005; 1/k por time = 0.005 (0,005 = piso, equivale a Poisson; valores negativos brutos foram cortados no piso).
