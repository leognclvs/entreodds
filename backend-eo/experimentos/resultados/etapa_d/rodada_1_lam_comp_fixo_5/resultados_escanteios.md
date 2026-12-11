# Etapa (d) — escanteios: resultados (DESENVOLVIMENTO, sem confirmação)

Jogos de teste: **n = 4424** (blocos O1..O4, 2025-08-01 a antes de 2026-12-01); só competições-temporadas com cobertura ≥ 90% e jogos com dado.

## 1. Todos os modelos (referência: B1_liga_NB; Δ negativo = melhor; ✔ IC inteiro < 0, ✘ IC inteiro > 0, ~ IC contém 0)

| modelo | log score total | RPS total | Brier Over 9.5 | log loss Over 9.5 | log score por time | Δ log score total vs ref [IC95] | Δ Brier Over 9.5 vs ref [IC95] |
|---|---|---|---|---|---|---|---|
| B3_frequencia | 2.7625 | 2.0071 | 0.2475 | 0.6881 | 2.4767 | +0.0874 [+0.0728; +0.1018] ✘ | +0.0011 [+0.0003; +0.0019] ✘ |
| B1_liga_Poisson | 2.6885 | 2.0038 | 0.2466 | 0.6863 | 2.4809 | +0.0134 [+0.0090; +0.0178] ✘ | +0.0002 [-0.0001; +0.0006] ~ |
| B1_liga_NB | 2.6751 | 1.9974 | 0.2463 | 0.6858 | 2.4123 | (referência) | (referência) |
| B2_liga_decaida365_NB | 2.6749 | 1.9971 | 0.2463 | 0.6857 | 2.4122 | -0.0002 [-0.0008; +0.0003] ~ | -0.0000 [-0.0002; +0.0001] ~ |
| L0_liga | 2.6840 | 2.0151 | 0.2486 | 0.6911 | 2.4182 | +0.0088 [+0.0058; +0.0120] ✘ | +0.0023 [+0.0012; +0.0034] ✘ |
| L1_time | 2.6870 | 2.0188 | 0.2491 | 0.6922 | 2.4124 | +0.0119 [+0.0068; +0.0174] ✘ | +0.0028 [+0.0010; +0.0047] ✘ |
| L2_time_rival | 2.6843 | 2.0103 | 0.2480 | 0.6899 | 2.4086 | +0.0092 [+0.0036; +0.0148] ✘ | +0.0017 [-0.0002; +0.0036] ~ |
| L3_time_rival_arbitro | 2.6926 | 2.0206 | 0.2495 | 0.6932 | 2.4116 | +0.0175 [+0.0103; +0.0247] ✘ | +0.0032 [+0.0009; +0.0055] ✘ |
| L0_liga__Poisson | 2.6995 | 2.0224 | 0.2492 | 0.6927 | 2.4902 | +0.0244 [+0.0185; +0.0305] ✘ | +0.0028 [+0.0016; +0.0041] ✘ |
| L1_time__Poisson | 2.7022 | 2.0258 | 0.2498 | 0.6942 | 2.4783 | +0.0271 [+0.0198; +0.0351] ✘ | +0.0035 [+0.0016; +0.0056] ✘ |
| L2_time_rival__Poisson | 2.6963 | 2.0157 | 0.2485 | 0.6913 | 2.4686 | +0.0212 [+0.0136; +0.0287] ✘ | +0.0022 [+0.0002; +0.0042] ✘ |
| L3_time_rival_arbitro__Poisson | 2.7013 | 2.0246 | 0.2500 | 0.6944 | 2.4705 | +0.0262 [+0.0177; +0.0347] ✘ | +0.0036 [+0.0013; +0.0061] ✘ |

## 2. Escada de ablação (regra pré-registrada: o degrau ganha o lugar se o Δ do log score do total contra o degrau anterior tem IC95 inteiro < 0)

| degrau | Δ log score total vs degrau anterior [IC95] | Δ vs L0 (informativo, fora da regra) [IC95] | Δ vs B1_liga_NB [IC95] | veredito da regra |
|---|---|---|---|---|
| L0_liga | (base da escada) | (base) | +0.0088 [+0.0058; +0.0120] ✘ | — |
| L1_time | +0.0030 [-0.0010; +0.0071] ~ | +0.0030 [-0.0010; +0.0071] ~ | +0.0119 [+0.0068; +0.0174] ✘ | não ganha (IC contém 0 ou é pior) |
| L2_time_rival | -0.0027 [-0.0068; +0.0015] ~ | +0.0003 [-0.0043; +0.0049] ~ | +0.0092 [+0.0036; +0.0148] ✘ | não ganha (IC contém 0 ou é pior) |
| L3_time_rival_arbitro | +0.0083 [+0.0041; +0.0125] ✘ | +0.0086 [+0.0023; +0.0148] ✘ | +0.0175 [+0.0103; +0.0247] ✘ | não ganha (IC contém 0 ou é pior) |

**Último degrau da cadeia ininterrupta: L0_liga.**

## 3. Por linha Over/Under (L0_liga e frequência contra B1_liga_NB)

| linha | modelo | Brier modelo | Brier ref | ΔBrier [IC95] | Δ log loss [IC95] |
|---|---|---|---|---|---|
| 8.5 | L0_liga | 0.2290 | 0.2271 | +0.0019 [+0.0009; +0.0029] ✘ | +0.0048 [+0.0024; +0.0072] ✘ |
| 8.5 | L3_time_rival_arbitro | 0.2302 | 0.2271 | +0.0031 [+0.0010; +0.0051] ✘ | +0.0082 [+0.0033; +0.0131] ✘ |
| 8.5 | B3_frequencia | 0.2281 | 0.2271 | +0.0009 [+0.0000; +0.0019] ✘ | +0.0022 [+0.0002; +0.0043] ✘ |
| 9.5 | L0_liga | 0.2486 | 0.2463 | +0.0023 [+0.0012; +0.0034] ✘ | +0.0053 [+0.0028; +0.0080] ✘ |
| 9.5 | L3_time_rival_arbitro | 0.2495 | 0.2463 | +0.0032 [+0.0009; +0.0055] ✘ | +0.0074 [+0.0025; +0.0125] ✘ |
| 9.5 | B3_frequencia | 0.2475 | 0.2463 | +0.0011 [+0.0003; +0.0019] ✘ | +0.0024 [+0.0007; +0.0040] ✘ |
| 10.5 | L0_liga | 0.2445 | 0.2419 | +0.0026 [+0.0015; +0.0037] ✘ | +0.0061 [+0.0035; +0.0088] ✘ |
| 10.5 | L3_time_rival_arbitro | 0.2443 | 0.2419 | +0.0024 [+0.0000; +0.0048] ✘ | +0.0061 [+0.0008; +0.0113] ✘ |
| 10.5 | B3_frequencia | 0.2431 | 0.2419 | +0.0012 [+0.0004; +0.0020] ✘ | +0.0025 [+0.0007; +0.0042] ✘ |
| 11.5 | L0_liga | 0.2201 | 0.2184 | +0.0017 [+0.0008; +0.0027] ✘ | +0.0041 [+0.0018; +0.0065] ✘ |
| 11.5 | L3_time_rival_arbitro | 0.2208 | 0.2184 | +0.0023 [+0.0002; +0.0045] ✘ | +0.0066 [+0.0012; +0.0119] ✘ |
| 11.5 | B3_frequencia | 0.2195 | 0.2184 | +0.0011 [+0.0003; +0.0018] ✘ | +0.0024 [+0.0006; +0.0043] ✘ |

## 4. Por bloco temporal (contra B1_liga_NB)

| grupo | modelo | n | amostra | Δ log score total [IC95] | Δ Brier Over 9.5 [IC95] |
|---|---|---|---|---|---|
| O1 | L0_liga | 764 | publicavel | +0.0115 [+0.0029; +0.0212] ✘ | +0.0020 [-0.0012; +0.0054] ~ |
| O1 | L3_time_rival_arbitro | 764 | publicavel | +0.0202 [+0.0011; +0.0427] ✘ | +0.0038 [-0.0024; +0.0099] ~ |
| O2 | L0_liga | 1202 | publicavel | +0.0004 [-0.0020; +0.0029] ~ | -0.0000 [-0.0010; +0.0009] ~ |
| O2 | L3_time_rival_arbitro | 1202 | publicavel | +0.0078 [-0.0035; +0.0197] ~ | +0.0022 [-0.0021; +0.0063] ~ |
| O3 | L0_liga | 1518 | publicavel | +0.0184 [+0.0113; +0.0255] ✘ | +0.0055 [+0.0030; +0.0080] ✘ |
| O3 | L3_time_rival_arbitro | 1518 | publicavel | +0.0276 [+0.0152; +0.0402] ✘ | +0.0054 [+0.0013; +0.0094] ✘ |
| O4 | L0_liga | 940 | publicavel | +0.0021 [-0.0000; +0.0043] ~ | +0.0002 [-0.0005; +0.0010] ~ |
| O4 | L3_time_rival_arbitro | 940 | publicavel | +0.0114 [-0.0027; +0.0255] ~ | +0.0003 [-0.0046; +0.0050] ~ |

## 5. Por tipo de competição (contra B1_liga_NB)

| grupo | modelo | n | amostra | Δ log score total [IC95] | Δ Brier Over 9.5 [IC95] |
|---|---|---|---|---|---|
| liga | L0_liga | 3331 | publicavel | +0.0082 [+0.0051; +0.0116] ✘ | +0.0026 [+0.0015; +0.0037] ✘ |
| liga | L3_time_rival_arbitro | 3331 | publicavel | +0.0151 [+0.0069; +0.0231] ✘ | +0.0041 [+0.0015; +0.0069] ✘ |
| misto | L0_liga | 896 | publicavel | +0.0050 [-0.0010; +0.0114] ~ | -0.0003 [-0.0031; +0.0026] ~ |
| misto | L3_time_rival_arbitro | 896 | publicavel | +0.0121 [-0.0012; +0.0247] ~ | -0.0017 [-0.0064; +0.0027] ~ |
| copa | L0_liga | 197 | indicativo | +0.0369 [+0.0088; +0.0674] ✘ | +0.0087 [+0.0010; +0.0172] ✘ |
| copa | L3_time_rival_arbitro | 197 | indicativo | +0.0822 [+0.0239; +0.1507] ✘ | +0.0086 [-0.0037; +0.0213] ~ |

## 6. Por histórico dos times (jogos anteriores com dado do time com MENOS jogos) (contra B1_liga_NB)

| grupo | modelo | n | amostra | Δ log score total [IC95] | Δ Brier Over 9.5 [IC95] |
|---|---|---|---|---|---|
| 0 jogos | L0_liga | 285 | indicativo | +0.0926 [+0.0556; +0.1311] ✘ | +0.0260 [+0.0126; +0.0397] ✘ |
| 0 jogos | L3_time_rival_arbitro | 285 | indicativo | +0.1099 [+0.0580; +0.1666] ✘ | +0.0218 [+0.0082; +0.0358] ✘ |
| 1 a 3 jogos | L0_liga | 735 | publicavel | +0.0090 [-0.0006; +0.0185] ~ | +0.0004 [-0.0032; +0.0039] ~ |
| 1 a 3 jogos | L3_time_rival_arbitro | 735 | publicavel | +0.0171 [+0.0026; +0.0326] ✘ | -0.0013 [-0.0061; +0.0037] ~ |
| 4 ou mais | L0_liga | 3404 | publicavel | +0.0018 [+0.0006; +0.0031] ✘ | +0.0007 [+0.0002; +0.0012] ✘ |
| 4 ou mais | L3_time_rival_arbitro | 3404 | publicavel | +0.0099 [+0.0023; +0.0173] ✘ | +0.0026 [-0.0001; +0.0052] ~ |

## 7. Por árbitro conhecido (contra B1_liga_NB)

| grupo | modelo | n | amostra | Δ log score total [IC95] | Δ Brier Over 9.5 [IC95] |
|---|---|---|---|---|---|
| árbitro conhecido | L0_liga | 3719 | publicavel | +0.0095 [+0.0060; +0.0131] ✘ | +0.0027 [+0.0016; +0.0039] ✘ |
| árbitro conhecido | L3_time_rival_arbitro | 3719 | publicavel | +0.0188 [+0.0106; +0.0267] ✘ | +0.0039 [+0.0012; +0.0066] ✘ |
| árbitro desconhecido | L0_liga | 705 | publicavel | +0.0055 [-0.0005; +0.0124] ~ | -0.0000 [-0.0029; +0.0032] ~ |
| árbitro desconhecido | L3_time_rival_arbitro | 705 | publicavel | +0.0104 [-0.0043; +0.0254] ~ | -0.0008 [-0.0058; +0.0040] ~ |

## 8. Calibração da linha 9.5 (ECE; média prevista; frequência observada)

| modelo | ECE | prob. média | observado |
|---|---|---|---|
| B1_liga_NB | 0.0064 | 0.537 | 0.539 |
| B3_frequencia | 0.0164 | 0.538 | 0.539 |
| L0_liga | 0.0187 | 0.530 | 0.539 |

## 9. Hiperparâmetros escolhidos por bloco (só com o bloco anterior)

| degrau | bloco | meia-vida (dias) | λ time | λ árbitro | n seleção |
|---|---|---|---|---|---|
| L0_liga | O1 | 180.0 | 8.0 | — | 438 |
| L0_liga | O2 | 730.0 | 8.0 | — | 764 |
| L0_liga | O3 | 180.0 | 8.0 | — | 1202 |
| L0_liga | O4 | 1500.0 | 8.0 | — | 1518 |
| L1_time | O1 | 180.0 | 100.0 | — | 438 |
| L1_time | O2 | 180.0 | 100.0 | — | 764 |
| L1_time | O3 | 180.0 | 100.0 | — | 1202 |
| L1_time | O4 | 1500.0 | 100.0 | — | 1518 |
| L2_time_rival | O1 | 180.0 | 100.0 | — | 438 |
| L2_time_rival | O2 | 180.0 | 100.0 | — | 764 |
| L2_time_rival | O3 | 180.0 | 100.0 | — | 1202 |
| L2_time_rival | O4 | 1500.0 | 100.0 | — | 1518 |
| L3_time_rival_arbitro | O1 | 180.0 | 100.0 | 80.0 | 438 |
| L3_time_rival_arbitro | O2 | 180.0 | 100.0 | 80.0 | 764 |
| L3_time_rival_arbitro | O3 | 540.0 | 100.0 | 80.0 | 1202 |
| L3_time_rival_arbitro | O4 | 1500.0 | 100.0 | 80.0 | 1518 |

## 9b. Sensibilidade à grade (diagnóstico: TODOS os pontos da grade, sem seleção; Δ do log score médio do total contra B1_liga_NB; negativo = melhor)

| degrau | pontos | mínimo | mediana | máximo | pontos melhores que B1 |
|---|---|---|---|---|---|
| L0_liga | 4 | +0.0082 | +0.0084 | +0.0084 | 0 de 4 |
| L1_time | 12 | +0.0117 | +0.0374 | +0.0865 | 0 de 12 |
| L2_time_rival | 12 | +0.0087 | +0.0428 | +0.1241 | 0 de 12 |
| L3_time_rival_arbitro | 36 | +0.0180 | +0.0802 | +0.1675 | 0 de 36 |

## 10. Dispersão (B1, média dos reajustes): 1/k do total = 0.020; 1/k por time = 0.106 (0,005 = piso, equivale a Poisson; valores negativos brutos foram cortados no piso).
