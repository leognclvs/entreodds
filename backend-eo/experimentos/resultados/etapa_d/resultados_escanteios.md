# Etapa (d) — escanteios: resultados (DESENVOLVIMENTO, sem confirmação)

Jogos de teste: **n = 4424** (blocos O1..O4, 2025-08-01 a antes de 2026-12-01); só competições-temporadas com cobertura ≥ 90% e jogos com dado.

## 1. Todos os modelos (referência: B1_liga_NB; Δ negativo = melhor; ✔ IC inteiro < 0, ✘ IC inteiro > 0, ~ IC contém 0)

| modelo | log score total | RPS total | Brier Over 9.5 | log loss Over 9.5 | log score por time | Δ log score total vs ref [IC95] | Δ Brier Over 9.5 vs ref [IC95] |
|---|---|---|---|---|---|---|---|
| B3_frequencia | 2.7625 | 2.0071 | 0.2475 | 0.6881 | 2.4767 | +0.0874 [+0.0728; +0.1018] ✘ | +0.0011 [+0.0003; +0.0019] ✘ |
| B1_liga_Poisson | 2.6885 | 2.0038 | 0.2466 | 0.6863 | 2.4809 | +0.0134 [+0.0090; +0.0178] ✘ | +0.0002 [-0.0001; +0.0006] ~ |
| B1_liga_NB | 2.6751 | 1.9974 | 0.2463 | 0.6858 | 2.4123 | (referência) | (referência) |
| B2_liga_decaida365_NB | 2.6749 | 1.9971 | 0.2463 | 0.6857 | 2.4122 | -0.0002 [-0.0008; +0.0003] ~ | -0.0000 [-0.0002; +0.0001] ~ |
| L0_liga | 2.6762 | 1.9994 | 0.2466 | 0.6862 | 2.4118 | +0.0011 [+0.0001; +0.0023] ✘ | +0.0002 [-0.0002; +0.0006] ~ |
| L1_time | 2.6757 | 1.9979 | 0.2463 | 0.6857 | 2.4072 | +0.0006 [-0.0017; +0.0029] ~ | -0.0000 [-0.0009; +0.0008] ~ |
| L2_time_rival | 2.6733 | 1.9922 | 0.2454 | 0.6838 | 2.4027 | -0.0018 [-0.0044; +0.0007] ~ | -0.0009 [-0.0018; -0.0001] ✔ |
| L3_time_rival_arbitro | 2.6750 | 1.9943 | 0.2458 | 0.6847 | 2.4043 | -0.0001 [-0.0032; +0.0027] ~ | -0.0005 [-0.0016; +0.0005] ~ |
| L0_liga__Poisson | 2.6900 | 2.0059 | 0.2468 | 0.6867 | 2.4804 | +0.0149 [+0.0104; +0.0196] ✘ | +0.0004 [-0.0000; +0.0009] ~ |
| L1_time__Poisson | 2.6890 | 2.0041 | 0.2465 | 0.6862 | 2.4721 | +0.0139 [+0.0087; +0.0189] ✘ | +0.0002 [-0.0008; +0.0011] ~ |
| L2_time_rival__Poisson | 2.6854 | 1.9977 | 0.2455 | 0.6841 | 2.4635 | +0.0103 [+0.0051; +0.0155] ✘ | -0.0008 [-0.0018; +0.0002] ~ |
| L3_time_rival_arbitro__Poisson | 2.6862 | 1.9994 | 0.2460 | 0.6851 | 2.4659 | +0.0111 [+0.0057; +0.0162] ✘ | -0.0004 [-0.0015; +0.0007] ~ |

## 2. Escada de ablação (regra pré-registrada: o degrau ganha o lugar se o Δ do log score do total contra o degrau anterior tem IC95 inteiro < 0)

| degrau | Δ log score total vs degrau anterior [IC95] | Δ vs L0 (informativo, fora da regra) [IC95] | Δ vs B1_liga_NB [IC95] | veredito da regra |
|---|---|---|---|---|
| L0_liga | (base da escada) | (base) | +0.0011 [+0.0001; +0.0023] ✘ | — |
| L1_time | -0.0006 [-0.0027; +0.0014] ~ | -0.0006 [-0.0027; +0.0014] ~ | +0.0006 [-0.0017; +0.0029] ~ | não ganha (IC contém 0 ou é pior) |
| L2_time_rival | -0.0024 [-0.0046; -0.0001] ✔ | -0.0029 [-0.0054; -0.0006] ✔ | -0.0018 [-0.0044; +0.0007] ~ | GANHA o lugar |
| L3_time_rival_arbitro | +0.0017 [-0.0002; +0.0037] ~ | -0.0013 [-0.0042; +0.0014] ~ | -0.0001 [-0.0032; +0.0027] ~ | não ganha (IC contém 0 ou é pior) |

**Último degrau da cadeia ininterrupta: L0_liga.**

## 3. Por linha Over/Under (L0_liga e frequência contra B1_liga_NB)

| linha | modelo | Brier modelo | Brier ref | ΔBrier [IC95] | Δ log loss [IC95] |
|---|---|---|---|---|---|
| 8.5 | L0_liga | 0.2272 | 0.2271 | +0.0001 [-0.0002; +0.0005] ~ | +0.0003 [-0.0005; +0.0011] ~ |
| 8.5 | L3_time_rival_arbitro | 0.2267 | 0.2271 | -0.0004 [-0.0013; +0.0005] ~ | -0.0009 [-0.0029; +0.0011] ~ |
| 8.5 | B3_frequencia | 0.2281 | 0.2271 | +0.0009 [+0.0000; +0.0019] ✘ | +0.0022 [+0.0002; +0.0043] ✘ |
| 9.5 | L0_liga | 0.2466 | 0.2463 | +0.0002 [-0.0002; +0.0006] ~ | +0.0005 [-0.0003; +0.0013] ~ |
| 9.5 | L3_time_rival_arbitro | 0.2458 | 0.2463 | -0.0005 [-0.0016; +0.0005] ~ | -0.0011 [-0.0032; +0.0010] ~ |
| 9.5 | B3_frequencia | 0.2475 | 0.2463 | +0.0011 [+0.0003; +0.0019] ✘ | +0.0024 [+0.0007; +0.0040] ✘ |
| 10.5 | L0_liga | 0.2422 | 0.2419 | +0.0003 [-0.0000; +0.0007] ~ | +0.0007 [-0.0001; +0.0014] ~ |
| 10.5 | L3_time_rival_arbitro | 0.2410 | 0.2419 | -0.0009 [-0.0020; +0.0002] ~ | -0.0018 [-0.0041; +0.0003] ~ |
| 10.5 | B3_frequencia | 0.2431 | 0.2419 | +0.0012 [+0.0004; +0.0020] ✘ | +0.0025 [+0.0007; +0.0042] ✘ |
| 11.5 | L0_liga | 0.2187 | 0.2184 | +0.0003 [-0.0000; +0.0006] ~ | +0.0007 [-0.0001; +0.0015] ~ |
| 11.5 | L3_time_rival_arbitro | 0.2180 | 0.2184 | -0.0004 [-0.0014; +0.0005] ~ | -0.0009 [-0.0032; +0.0013] ~ |
| 11.5 | B3_frequencia | 0.2195 | 0.2184 | +0.0011 [+0.0003; +0.0018] ✘ | +0.0024 [+0.0006; +0.0043] ✘ |

## 4. Por bloco temporal (contra B1_liga_NB)

| grupo | modelo | n | amostra | Δ log score total [IC95] | Δ Brier Over 9.5 [IC95] |
|---|---|---|---|---|---|
| O1 | L0_liga | 764 | publicavel | +0.0022 [-0.0015; +0.0057] ~ | +0.0007 [-0.0005; +0.0019] ~ |
| O1 | L3_time_rival_arbitro | 764 | publicavel | +0.0005 [-0.0070; +0.0090] ~ | +0.0005 [-0.0023; +0.0033] ~ |
| O2 | L0_liga | 1202 | publicavel | +0.0004 [-0.0007; +0.0014] ~ | -0.0001 [-0.0005; +0.0003] ~ |
| O2 | L3_time_rival_arbitro | 1202 | publicavel | -0.0016 [-0.0069; +0.0039] ~ | -0.0004 [-0.0024; +0.0016] ~ |
| O3 | L0_liga | 1518 | publicavel | +0.0019 [-0.0002; +0.0039] ~ | +0.0005 [-0.0002; +0.0013] ~ |
| O3 | L3_time_rival_arbitro | 1518 | publicavel | +0.0019 [-0.0025; +0.0064] ~ | -0.0004 [-0.0019; +0.0011] ~ |
| O4 | L0_liga | 940 | publicavel | +0.0000 [-0.0018; +0.0019] ~ | -0.0003 [-0.0009; +0.0004] ~ |
| O4 | L3_time_rival_arbitro | 940 | publicavel | -0.0020 [-0.0087; +0.0049] ~ | -0.0018 [-0.0042; +0.0005] ~ |

## 5. Por tipo de competição (contra B1_liga_NB)

| grupo | modelo | n | amostra | Δ log score total [IC95] | Δ Brier Over 9.5 [IC95] |
|---|---|---|---|---|---|
| liga | L0_liga | 3331 | publicavel | +0.0006 [-0.0004; +0.0016] ~ | +0.0002 [-0.0002; +0.0006] ~ |
| liga | L3_time_rival_arbitro | 3331 | publicavel | -0.0019 [-0.0052; +0.0014] ~ | -0.0004 [-0.0016; +0.0008] ~ |
| misto | L0_liga | 896 | publicavel | +0.0007 [-0.0017; +0.0032] ~ | -0.0005 [-0.0013; +0.0004] ~ |
| misto | L3_time_rival_arbitro | 896 | publicavel | +0.0009 [-0.0045; +0.0062] ~ | -0.0016 [-0.0034; +0.0001] ~ |
| copa | L0_liga | 197 | indicativo | +0.0129 [-0.0004; +0.0261] ~ | +0.0039 [-0.0005; +0.0080] ~ |
| copa | L3_time_rival_arbitro | 197 | indicativo | +0.0247 [+0.0038; +0.0477] ✘ | +0.0025 [-0.0032; +0.0084] ~ |

## 6. Por histórico dos times (jogos anteriores com dado do time com MENOS jogos) (contra B1_liga_NB)

| grupo | modelo | n | amostra | Δ log score total [IC95] | Δ Brier Over 9.5 [IC95] |
|---|---|---|---|---|---|
| 0 jogos | L0_liga | 285 | indicativo | +0.0047 [-0.0029; +0.0123] ~ | +0.0005 [-0.0020; +0.0032] ~ |
| 0 jogos | L3_time_rival_arbitro | 285 | indicativo | +0.0090 [-0.0047; +0.0252] ~ | -0.0013 [-0.0045; +0.0018] ~ |
| 1 a 3 jogos | L0_liga | 735 | publicavel | +0.0032 [-0.0001; +0.0064] ~ | +0.0005 [-0.0008; +0.0017] ~ |
| 1 a 3 jogos | L3_time_rival_arbitro | 735 | publicavel | +0.0045 [-0.0010; +0.0105] ~ | -0.0008 [-0.0025; +0.0010] ~ |
| 4 ou mais | L0_liga | 3404 | publicavel | +0.0004 [-0.0006; +0.0014] ~ | +0.0002 [-0.0002; +0.0005] ~ |
| 4 ou mais | L3_time_rival_arbitro | 3404 | publicavel | -0.0019 [-0.0053; +0.0014] ~ | -0.0004 [-0.0017; +0.0008] ~ |

## 7. Por árbitro conhecido (contra B1_liga_NB)

| grupo | modelo | n | amostra | Δ log score total [IC95] | Δ Brier Over 9.5 [IC95] |
|---|---|---|---|---|---|
| árbitro conhecido | L0_liga | 3719 | publicavel | +0.0013 [+0.0000; +0.0025] ✘ | +0.0003 [-0.0002; +0.0007] ~ |
| árbitro conhecido | L3_time_rival_arbitro | 3719 | publicavel | -0.0001 [-0.0034; +0.0032] ~ | -0.0004 [-0.0016; +0.0008] ~ |
| árbitro desconhecido | L0_liga | 705 | publicavel | +0.0005 [-0.0011; +0.0020] ~ | -0.0001 [-0.0006; +0.0004] ~ |
| árbitro desconhecido | L3_time_rival_arbitro | 705 | publicavel | -0.0004 [-0.0058; +0.0049] ~ | -0.0012 [-0.0028; +0.0004] ~ |

## 8. Calibração da linha 9.5 (ECE; média prevista; frequência observada)

| modelo | ECE | prob. média | observado |
|---|---|---|---|
| B1_liga_NB | 0.0064 | 0.537 | 0.539 |
| B3_frequencia | 0.0164 | 0.538 | 0.539 |
| L0_liga | 0.0067 | 0.533 | 0.539 |

## 9. Hiperparâmetros escolhidos por bloco (só com o bloco anterior)

| degrau | bloco | λ competição | meia-vida (dias) | λ time | λ árbitro | n seleção |
|---|---|---|---|---|---|---|
| L0_liga | O1 | 100.0 | 180.0 | 8.0 | — | 438 |
| L0_liga | O2 | 100.0 | 1500.0 | 8.0 | — | 764 |
| L0_liga | O3 | 100.0 | 180.0 | 8.0 | — | 1202 |
| L0_liga | O4 | 100.0 | 1500.0 | 8.0 | — | 1518 |
| L1_time | O1 | 100.0 | 180.0 | 300.0 | — | 438 |
| L1_time | O2 | 100.0 | 540.0 | 300.0 | — | 764 |
| L1_time | O3 | 100.0 | 180.0 | 300.0 | — | 1202 |
| L1_time | O4 | 100.0 | 540.0 | 300.0 | — | 1518 |
| L2_time_rival | O1 | 100.0 | 180.0 | 300.0 | — | 438 |
| L2_time_rival | O2 | 100.0 | 540.0 | 300.0 | — | 764 |
| L2_time_rival | O3 | 100.0 | 540.0 | 300.0 | — | 1202 |
| L2_time_rival | O4 | 100.0 | 1500.0 | 300.0 | — | 1518 |
| L3_time_rival_arbitro | O1 | 100.0 | 180.0 | 300.0 | 250.0 | 438 |
| L3_time_rival_arbitro | O2 | 100.0 | 180.0 | 300.0 | 250.0 | 764 |
| L3_time_rival_arbitro | O3 | 100.0 | 180.0 | 300.0 | 250.0 | 1202 |
| L3_time_rival_arbitro | O4 | 100.0 | 540.0 | 300.0 | 250.0 | 1518 |

## 9b. Sensibilidade à grade (diagnóstico: TODOS os pontos da grade, sem seleção; Δ do log score médio do total contra B1_liga_NB; negativo = melhor)

| degrau | pontos | mínimo | mediana | máximo | pontos melhores que B1 |
|---|---|---|---|---|---|
| L0_liga | 12 | +0.0005 | +0.0037 | +0.0084 | 0 de 12 |
| L1_time | 45 | +0.0000 | +0.0192 | +0.0865 | 0 de 45 |
| L2_time_rival | 45 | -0.0020 | +0.0191 | +0.1241 | 3 de 45 |
| L3_time_rival_arbitro | 180 | -0.0004 | +0.0643 | +0.1675 | 2 de 180 |

## 10. Dispersão (B1, média dos reajustes): 1/k do total = 0.020; 1/k por time = 0.106 (0,005 = piso, equivale a Poisson; valores negativos brutos foram cortados no piso).
