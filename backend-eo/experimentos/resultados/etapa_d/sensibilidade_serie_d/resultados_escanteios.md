# Etapa (d) — escanteios: resultados (DESENVOLVIMENTO, sem confirmação)

Jogos de teste: **n = 4969** (blocos O1..O4, 2025-08-01 a antes de 2026-12-01); só competições-temporadas com cobertura ≥ 90% e jogos com dado.

## 1. Todos os modelos (referência: B1_liga_NB; Δ negativo = melhor; ✔ IC inteiro < 0, ✘ IC inteiro > 0, ~ IC contém 0)

| modelo | log score total | RPS total | Brier Over 9.5 | log loss Over 9.5 | log score por time | Δ log score total vs ref [IC95] | Δ Brier Over 9.5 vs ref [IC95] |
|---|---|---|---|---|---|---|---|
| B3_frequencia | 2.7539 | 2.0003 | 0.2478 | 0.6888 | 2.4709 | +0.0817 [+0.0684; +0.0952] ✘ | +0.0010 [+0.0003; +0.0018] ✘ |
| B1_liga_Poisson | 2.6857 | 1.9978 | 0.2469 | 0.6870 | 2.4780 | +0.0135 [+0.0095; +0.0175] ✘ | +0.0002 [-0.0002; +0.0006] ~ |
| B1_liga_NB | 2.6722 | 1.9914 | 0.2467 | 0.6866 | 2.4090 | (referência) | (referência) |
| B2_liga_decaida365_NB | 2.6720 | 1.9910 | 0.2467 | 0.6865 | 2.4088 | -0.0003 [-0.0007; +0.0002] ~ | -0.0000 [-0.0002; +0.0001] ~ |
| L0_liga | 2.6733 | 1.9935 | 0.2470 | 0.6871 | 2.4084 | +0.0011 [+0.0002; +0.0020] ✘ | +0.0003 [-0.0001; +0.0006] ~ |
| L1_time | 2.6729 | 1.9922 | 0.2468 | 0.6868 | 2.4039 | +0.0006 [-0.0014; +0.0028] ~ | +0.0001 [-0.0007; +0.0009] ~ |
| L2_time_rival | 2.6705 | 1.9866 | 0.2459 | 0.6848 | 2.3994 | -0.0017 [-0.0040; +0.0006] ~ | -0.0009 [-0.0017; -0.0001] ✔ |
| L3_time_rival_arbitro | 2.6721 | 1.9886 | 0.2462 | 0.6855 | 2.4009 | -0.0002 [-0.0028; +0.0024] ~ | -0.0005 [-0.0015; +0.0004] ~ |
| L0_liga__Poisson | 2.6872 | 2.0000 | 0.2472 | 0.6875 | 2.4774 | +0.0150 [+0.0109; +0.0191] ✘ | +0.0005 [+0.0000; +0.0009] ✘ |
| L1_time__Poisson | 2.6864 | 1.9985 | 0.2471 | 0.6873 | 2.4693 | +0.0141 [+0.0095; +0.0188] ✘ | +0.0003 [-0.0005; +0.0012] ~ |
| L2_time_rival__Poisson | 2.6827 | 1.9922 | 0.2460 | 0.6851 | 2.4607 | +0.0105 [+0.0061; +0.0151] ✘ | -0.0007 [-0.0016; +0.0001] ~ |
| L3_time_rival_arbitro__Poisson | 2.6835 | 1.9938 | 0.2464 | 0.6859 | 2.4629 | +0.0113 [+0.0067; +0.0162] ✘ | -0.0004 [-0.0014; +0.0006] ~ |

## 2. Escada de ablação (regra pré-registrada: o degrau ganha o lugar se o Δ do log score do total contra o degrau anterior tem IC95 inteiro < 0)

| degrau | Δ log score total vs degrau anterior [IC95] | Δ vs L0 (informativo, fora da regra) [IC95] | Δ vs B1_liga_NB [IC95] | veredito da regra |
|---|---|---|---|---|
| L0_liga | (base da escada) | (base) | +0.0011 [+0.0002; +0.0020] ✘ | — |
| L1_time | -0.0004 [-0.0023; +0.0015] ~ | -0.0004 [-0.0023; +0.0015] ~ | +0.0006 [-0.0014; +0.0028] ~ | não ganha (IC contém 0 ou é pior) |
| L2_time_rival | -0.0024 [-0.0044; -0.0004] ✔ | -0.0028 [-0.0050; -0.0006] ✔ | -0.0017 [-0.0040; +0.0006] ~ | GANHA o lugar |
| L3_time_rival_arbitro | +0.0016 [-0.0002; +0.0033] ~ | -0.0012 [-0.0038; +0.0012] ~ | -0.0002 [-0.0028; +0.0024] ~ | não ganha (IC contém 0 ou é pior) |

**Último degrau da cadeia ininterrupta: L0_liga.**

## 3. Por linha Over/Under (L0_liga e frequência contra B1_liga_NB)

| linha | modelo | Brier modelo | Brier ref | ΔBrier [IC95] | Δ log loss [IC95] |
|---|---|---|---|---|---|
| 8.5 | L0_liga | 0.2282 | 0.2280 | +0.0001 [-0.0002; +0.0004] ~ | +0.0003 [-0.0003; +0.0010] ~ |
| 8.5 | L3_time_rival_arbitro | 0.2276 | 0.2280 | -0.0004 [-0.0012; +0.0004] ~ | -0.0008 [-0.0027; +0.0010] ~ |
| 8.5 | B3_frequencia | 0.2288 | 0.2280 | +0.0008 [-0.0000; +0.0017] ~ | +0.0020 [+0.0001; +0.0039] ✘ |
| 9.5 | L0_liga | 0.2470 | 0.2467 | +0.0003 [-0.0001; +0.0006] ~ | +0.0005 [-0.0001; +0.0012] ~ |
| 9.5 | L3_time_rival_arbitro | 0.2462 | 0.2467 | -0.0005 [-0.0015; +0.0004] ~ | -0.0011 [-0.0030; +0.0008] ~ |
| 9.5 | B3_frequencia | 0.2478 | 0.2467 | +0.0010 [+0.0003; +0.0018] ✘ | +0.0022 [+0.0006; +0.0037] ✘ |
| 10.5 | L0_liga | 0.2412 | 0.2409 | +0.0004 [+0.0000; +0.0007] ✘ | +0.0007 [+0.0001; +0.0014] ✘ |
| 10.5 | L3_time_rival_arbitro | 0.2401 | 0.2409 | -0.0008 [-0.0018; +0.0001] ~ | -0.0016 [-0.0037; +0.0003] ~ |
| 10.5 | B3_frequencia | 0.2419 | 0.2409 | +0.0011 [+0.0003; +0.0018] ✘ | +0.0023 [+0.0007; +0.0039] ✘ |
| 11.5 | L0_liga | 0.2160 | 0.2157 | +0.0003 [+0.0000; +0.0006] ✘ | +0.0007 [+0.0000; +0.0013] ✘ |
| 11.5 | L3_time_rival_arbitro | 0.2153 | 0.2157 | -0.0004 [-0.0013; +0.0004] ~ | -0.0008 [-0.0028; +0.0010] ~ |
| 11.5 | B3_frequencia | 0.2167 | 0.2157 | +0.0010 [+0.0003; +0.0017] ✘ | +0.0022 [+0.0005; +0.0039] ✘ |

## 4. Por bloco temporal (contra B1_liga_NB)

| grupo | modelo | n | amostra | Δ log score total [IC95] | Δ Brier Over 9.5 [IC95] |
|---|---|---|---|---|---|
| O1 | L0_liga | 764 | publicavel | +0.0022 [-0.0015; +0.0057] ~ | +0.0007 [-0.0005; +0.0019] ~ |
| O1 | L3_time_rival_arbitro | 764 | publicavel | +0.0005 [-0.0070; +0.0090] ~ | +0.0005 [-0.0023; +0.0033] ~ |
| O2 | L0_liga | 1683 | publicavel | +0.0004 [-0.0004; +0.0012] ~ | +0.0000 [-0.0003; +0.0003] ~ |
| O2 | L3_time_rival_arbitro | 1683 | publicavel | -0.0010 [-0.0051; +0.0032] ~ | -0.0004 [-0.0019; +0.0011] ~ |
| O3 | L0_liga | 1582 | publicavel | +0.0018 [-0.0002; +0.0037] ~ | +0.0006 [-0.0002; +0.0013] ~ |
| O3 | L3_time_rival_arbitro | 1582 | publicavel | +0.0017 [-0.0026; +0.0061] ~ | -0.0004 [-0.0017; +0.0011] ~ |
| O4 | L0_liga | 940 | publicavel | +0.0001 [-0.0017; +0.0018] ~ | -0.0002 [-0.0009; +0.0004] ~ |
| O4 | L3_time_rival_arbitro | 940 | publicavel | -0.0022 [-0.0089; +0.0046] ~ | -0.0017 [-0.0041; +0.0005] ~ |

## 5. Por tipo de competição (contra B1_liga_NB)

| grupo | modelo | n | amostra | Δ log score total [IC95] | Δ Brier Over 9.5 [IC95] |
|---|---|---|---|---|---|
| liga | L0_liga | 3331 | publicavel | +0.0007 [-0.0003; +0.0017] ~ | +0.0002 [-0.0001; +0.0006] ~ |
| liga | L3_time_rival_arbitro | 3331 | publicavel | -0.0019 [-0.0051; +0.0014] ~ | -0.0004 [-0.0016; +0.0008] ~ |
| misto | L0_liga | 1441 | publicavel | +0.0005 [-0.0010; +0.0020] ~ | -0.0002 [-0.0007; +0.0004] ~ |
| misto | L3_time_rival_arbitro | 1441 | publicavel | +0.0006 [-0.0032; +0.0044] ~ | -0.0012 [-0.0025; +0.0001] ~ |
| copa | L0_liga | 197 | indicativo | +0.0122 [-0.0014; +0.0251] ~ | +0.0039 [-0.0005; +0.0080] ~ |
| copa | L3_time_rival_arbitro | 197 | indicativo | +0.0231 [+0.0028; +0.0459] ✘ | +0.0025 [-0.0032; +0.0083] ~ |

## 6. Por histórico dos times (jogos anteriores com dado do time com MENOS jogos) (contra B1_liga_NB)

| grupo | modelo | n | amostra | Δ log score total [IC95] | Δ Brier Over 9.5 [IC95] |
|---|---|---|---|---|---|
| 0 jogos | L0_liga | 336 | publicavel | +0.0059 [-0.0004; +0.0120] ~ | +0.0011 [-0.0010; +0.0031] ~ |
| 0 jogos | L3_time_rival_arbitro | 336 | publicavel | +0.0093 [-0.0024; +0.0226] ~ | -0.0005 [-0.0031; +0.0019] ~ |
| 1 a 3 jogos | L0_liga | 874 | publicavel | +0.0028 [+0.0001; +0.0055] ✘ | +0.0005 [-0.0005; +0.0015] ~ |
| 1 a 3 jogos | L3_time_rival_arbitro | 874 | publicavel | +0.0029 [-0.0016; +0.0079] ~ | -0.0006 [-0.0020; +0.0008] ~ |
| 4 ou mais | L0_liga | 3759 | publicavel | +0.0003 [-0.0007; +0.0012] ~ | +0.0001 [-0.0002; +0.0005] ~ |
| 4 ou mais | L3_time_rival_arbitro | 3759 | publicavel | -0.0017 [-0.0048; +0.0015] ~ | -0.0005 [-0.0016; +0.0006] ~ |

## 7. Por árbitro conhecido (contra B1_liga_NB)

| grupo | modelo | n | amostra | Δ log score total [IC95] | Δ Brier Over 9.5 [IC95] |
|---|---|---|---|---|---|
| árbitro conhecido | L0_liga | 3719 | publicavel | +0.0013 [+0.0001; +0.0026] ✘ | +0.0003 [-0.0001; +0.0008] ~ |
| árbitro conhecido | L3_time_rival_arbitro | 3719 | publicavel | -0.0002 [-0.0034; +0.0030] ~ | -0.0004 [-0.0016; +0.0008] ~ |
| árbitro desconhecido | L0_liga | 1250 | publicavel | +0.0003 [-0.0007; +0.0013] ~ | +0.0000 [-0.0003; +0.0004] ~ |
| árbitro desconhecido | L3_time_rival_arbitro | 1250 | publicavel | -0.0002 [-0.0039; +0.0036] ~ | -0.0010 [-0.0021; +0.0003] ~ |

## 8. Calibração da linha 9.5 (ECE; média prevista; frequência observada)

| modelo | ECE | prob. média | observado |
|---|---|---|---|
| B1_liga_NB | 0.0064 | 0.531 | 0.534 |
| B3_frequencia | 0.0166 | 0.533 | 0.534 |
| L0_liga | 0.0075 | 0.527 | 0.534 |

## 9. Hiperparâmetros escolhidos por bloco (só com o bloco anterior)

| degrau | bloco | λ competição | meia-vida (dias) | λ time | λ árbitro | n seleção |
|---|---|---|---|---|---|---|
| L0_liga | O1 | 100.0 | 180.0 | 8.0 | — | 438 |
| L0_liga | O2 | 100.0 | 1500.0 | 8.0 | — | 764 |
| L0_liga | O3 | 100.0 | 180.0 | 8.0 | — | 1683 |
| L0_liga | O4 | 100.0 | 1500.0 | 8.0 | — | 1582 |
| L1_time | O1 | 100.0 | 180.0 | 300.0 | — | 438 |
| L1_time | O2 | 100.0 | 540.0 | 300.0 | — | 764 |
| L1_time | O3 | 100.0 | 180.0 | 300.0 | — | 1683 |
| L1_time | O4 | 100.0 | 540.0 | 300.0 | — | 1582 |
| L2_time_rival | O1 | 100.0 | 180.0 | 300.0 | — | 438 |
| L2_time_rival | O2 | 100.0 | 540.0 | 300.0 | — | 764 |
| L2_time_rival | O3 | 100.0 | 540.0 | 300.0 | — | 1683 |
| L2_time_rival | O4 | 100.0 | 540.0 | 300.0 | — | 1582 |
| L3_time_rival_arbitro | O1 | 100.0 | 180.0 | 300.0 | 250.0 | 438 |
| L3_time_rival_arbitro | O2 | 100.0 | 180.0 | 300.0 | 250.0 | 764 |
| L3_time_rival_arbitro | O3 | 100.0 | 180.0 | 300.0 | 250.0 | 1683 |
| L3_time_rival_arbitro | O4 | 100.0 | 540.0 | 300.0 | 250.0 | 1582 |

## 9b. Sensibilidade à grade (diagnóstico: TODOS os pontos da grade, sem seleção; Δ do log score médio do total contra B1_liga_NB; negativo = melhor)

| degrau | pontos | mínimo | mediana | máximo | pontos melhores que B1 |
|---|---|---|---|---|---|
| L0_liga | 12 | +0.0006 | +0.0034 | +0.0076 | 0 de 12 |
| L1_time | 45 | +0.0002 | +0.0202 | +0.0907 | 0 de 45 |
| L2_time_rival | 45 | -0.0018 | +0.0202 | +0.1299 | 3 de 45 |
| L3_time_rival_arbitro | 180 | -0.0004 | +0.0620 | +0.1690 | 2 de 180 |

## 10. Dispersão (B1, média dos reajustes): 1/k do total = 0.020; 1/k por time = 0.107 (0,005 = piso, equivale a Poisson; valores negativos brutos foram cortados no piso).
