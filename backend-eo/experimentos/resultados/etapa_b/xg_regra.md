# Regra de xG ausente (etapa b)

Regra: xG 0 nos dois lados ⇒ sem dado (`None`). Exceção: 1–2 finalizações no jogo e nenhum chute no alvo (xG 0 plausível).

- Jogos encerrados: 8367
- xG 0/0: 2626  (finalizações = 0: 1536; finalizações > 0: 1090)
- **Casos na exceção plausível (mantêm o valor): 0**
- Finalizações totais nos 1090 casos com finalizações: mín 12, mediana 27, máx 55; com chute no alvo > 0: 1090
- **Jogos que MUDAM de classe (de 'xG = 0 como valor' para 'sem dado'): 1090** (os 1536 sem finalizações já eram sem dado de fato, mas o v0 também os tratava como zero)
- Total com xG = None após a regra: 2626 (31.4%)
- Jogos com xG 0 em **um só lado** (mantidos como valor): 4

## Os jogos com xG 0 em um só lado

| competição | data | jogo | xG casa | xG fora | finalizações casa | finalizações fora |
|---|---|---|---|---|---|---|
| Bundesliga 24/25 | 2024-09-21 | SV Werder Bremen x FC Bayern München | 0.0 | 3.02 | 0 | 25 |
| 3. Liga 24/25 | 2025-01-19 | SV Waldhof Mannheim x FC Ingolstadt 04 | 3.18 | 0.0 | 21 | 0 |
| Campeonato Paranaense 2026 | 2026-02-03 | Athletico x Foz do Iguaçu | 4.92 | 0.0 | 25 | 1 |
| Libertadores 2026 | 2026-04-29 | Cruzeiro x Boca Juniors | 1.32 | 0.0 | 11 | 0 |

## Casos na exceção plausível (1–2 finalizações)
Nenhum.


## Jogos sem dado por competição e temporada
| competição | temporada | sem dado | jogos | % |
|---|---|---|---|---|
| Brasileirão Série D | 2026 | 506 | 610 | 83.0 |
| FA Cup | 26/27 | 326 | 326 | 100.0 |
| 2. Bundesliga | 24/25 | 308 | 308 | 100.0 |
| 2. Bundesliga | 23/24 | 308 | 308 | 100.0 |
| Conference League | 26/27 | 210 | 246 | 85.4 |
| Taça de Portugal | 26/27 | 114 | 114 | 100.0 |
| Regionalliga Nord | 26/27 | 108 | 108 | 100.0 |
| Ligue 2 | 26/27 | 99 | 99 | 100.0 |
| Segunda Liga | 26/27 | 81 | 81 | 100.0 |
| Champions League | 26/27 | 77 | 148 | 52.0 |
| DFB Pokal | 24/25 | 63 | 63 | 100.0 |
| DFB Pokal | 25/26 | 63 | 63 | 100.0 |
| Copa del Rey | 26/27 | 61 | 61 | 100.0 |
| Paranaense 2ª Divisão | 2026 | 59 | 59 | 100.0 |
| Europa League | 26/27 | 56 | 111 | 50.5 |
| Copa do Brasil | 2026 | 54 | 152 | 35.5 |
| DFB Pokal | 26/27 | 48 | 48 | 100.0 |
| Coppa Italia | 26/27 | 28 | 28 | 100.0 |
| Copa Sul-Sudeste  | 2026 | 22 | 22 | 100.0 |
| Brasileirão Série C | 2026 | 8 | 216 | 3.7 |
| EFL League Two | 26/27 | 4 | 164 | 2.4 |
| 3. Liga | 24/25 | 4 | 380 | 1.1 |
| 3. Liga | 25/26 | 4 | 380 | 1.1 |
| Bundesliga | 24/25 | 3 | 308 | 1.0 |
| 2. Bundesliga | 25/26 | 2 | 308 | 0.6 |
| EFL Cup | 26/27 | 2 | 82 | 2.4 |
| Bundesliga | 23/24 | 2 | 308 | 0.6 |
| Bundesliga | 25/26 | 2 | 308 | 0.6 |
| Bundesliga | 26/27 | 1 | 72 | 1.4 |
| 3. Liga | 23/24 | 1 | 380 | 0.3 |
| Coupe de France | 26/27 | 1 | 1 | 100.0 |
| Franz Beckenbauer Supercup | 26/27 | 1 | 1 | 100.0 |