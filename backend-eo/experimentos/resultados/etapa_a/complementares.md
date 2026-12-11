# Análises complementares — etapa (a)

## 1. Viés de gols (λ previsto vs gols reais)
### Por tipo
| tipo | n | gols_reais_total | lambda_total_previsto | vies_% | gols_casa_real | lambda_casa | gols_fora_real | lambda_fora | ataque_medio | defesa_media |
|---|---|---|---|---|---|---|---|---|---|---|
| copa | 122.0 | 2.6066 | 2.511 | -3.6674 | 1.5574 | 1.3898 | 1.0492 | 1.1212 | 0.8335 | 1.0761 |
| liga | 5142.0 | 2.9199 | 2.2815 | -21.8644 | 1.6077 | 1.2734 | 1.3121 | 1.0081 | 0.7067 | 1.0152 |
| misto | 1291.0 | 2.4702 | 1.8739 | -24.1398 | 1.4284 | 1.0448 | 1.0418 | 0.8291 | 0.7209 | 1.0403 |

### Por regra de xG do próprio jogo (indica se a temporada tem xG)
| xg_regra | n | gols_reais_total | lambda_total_previsto | vies_% | gols_casa_real | lambda_casa | gols_fora_real | lambda_fora | ataque_medio | defesa_media |
|---|---|---|---|---|---|---|---|---|---|---|
| com_xg | 4866.0 | 2.8387 | 2.4681 | -13.0533 | 1.5779 | 1.3771 | 1.2608 | 1.091 | 0.7858 | 1.0048 |
| sem_dado_AVISAR | 830.0 | 2.9482 | 1.424 | -51.699 | 1.6108 | 0.7943 | 1.3373 | 0.6298 | 0.4604 | 1.0692 |
| sem_dado_certo | 855.0 | 2.6316 | 1.4664 | -44.2749 | 1.4971 | 0.8196 | 1.1345 | 0.6468 | 0.5338 | 1.0685 |
| xg_um_lado_zero | 4.0 | 2.75 | 2.7777 | 1.0077 | 1.5 | 1.2572 | 1.25 | 1.5205 | 0.9647 | 1.0161 |

### Por competição (publicáveis, n >= 300)
| competition | n | gols_reais_total | lambda_total_previsto | vies_% | gols_casa_real | lambda_casa | gols_fora_real | lambda_fora | ataque_medio | defesa_media |
|---|---|---|---|---|---|---|---|---|---|---|
| 2. Bundesliga | 936.0 | 3.0246 | 1.8195 | -39.8439 | 1.6709 | 1.0141 | 1.3536 | 0.8054 | 0.5543 | 1.0435 |
| Brasileirão Série D | 513.0 | 2.2593 | 1.7233 | -23.724 | 1.3333 | 0.9677 | 0.9259 | 0.7556 | 0.691 | 1.0538 |
| Brasileirão Série B | 340.0 | 2.3441 | 1.9446 | -17.0413 | 1.3382 | 1.0929 | 1.0059 | 0.8517 | 0.7617 | 1.0036 |
| 3. Liga | 1180.0 | 3.0093 | 2.5328 | -15.835 | 1.6466 | 1.4116 | 1.3627 | 1.1212 | 0.7647 | 1.0029 |
| Brasileirão Série A | 314.0 | 2.6178 | 2.2798 | -12.9146 | 1.4936 | 1.2803 | 1.1242 | 0.9995 | 0.7564 | 1.003 |
| Bundesliga | 918.0 | 3.1939 | 2.7894 | -12.6638 | 1.7484 | 1.5592 | 1.4455 | 1.2302 | 0.7518 | 1.005 |

## 2. 1X2 nas ligas, com xG x sem xG (no jogo avaliado)
| grupo (ligas) | n | Brier v0 | Brier freq | ΔBrier v0-freq | IC95 baixo | IC95 alto |
|---|---|---|---|---|---|---|
| com_xg | 4262 | 0.6302 | 0.6505 | -0.0203 | -0.0264 | -0.014 |
| sem_xg(sem_dado_AVISAR) | 717 | 0.6808 | 0.6564 | 0.0243 | 0.006 | 0.0428 |
| sem_xg(sem_dado_certo) | 161 | 0.6706 | 0.6727 | -0.0021 | -0.0453 | 0.0428 |
| sem_xg(xg_um_lado_zero) | 2 | 0.5199 | 0.7705 | -0.2506 | -0.5101 | 0.0088 |

## 3. Over 2,5 nas ligas, com xG x sem xG
| grupo (ligas) | n | Brier v0 | Brier freq | freq real Over2.5 | prob média v0 | ΔBrier v0-freq | IC95 baixo | IC95 alto |
|---|---|---|---|---|---|---|---|---|
| com_xg | 4262 | 0.261 | 0.2448 | 0.5554 | 0.4386 | 0.0162 | 0.0112 | 0.0211 |
| sem_xg(sem_dado_AVISAR) | 717 | 0.4236 | 0.2449 | 0.5844 | 0.1577 | 0.1787 | 0.1485 | 0.2094 |
| sem_xg(sem_dado_certo) | 161 | 0.3374 | 0.2336 | 0.5528 | 0.2515 | 0.1038 | 0.0513 | 0.1549 |
| sem_xg(xg_um_lado_zero) | 2 | 0.1741 | 0.2146 | 0.5 | 0.5855 | -0.0405 | -0.0463 | -0.0347 |

## 4. Média MACRO entre ligas de pontos corridos publicáveis (cada liga pesa igual)
| métrica | ligas | macro v0 | macro freq | Δ macro v0-freq | IC95 baixo | IC95 alto |
|---|---|---|---|---|---|---|
| Brier 1X2 | 5 | 0.6331 | 0.6487 | -0.0157 | -0.0226 | -0.0093 |
| LogLoss 1X2 | 5 | 1.0523 | 1.0732 | -0.0209 | -0.03 | -0.0112 |
| RPS 1X2 | 5 | 0.2191 | 0.2281 | -0.009 | -0.0118 | -0.006 |
| Brier Over 2,5 | 5 | 0.2815 | 0.2446 | 0.0369 | 0.0298 | 0.0435 |
| Brier Ambos Marcam | 5 | 0.2714 | 0.2444 | 0.0269 | 0.0202 | 0.0335 |
