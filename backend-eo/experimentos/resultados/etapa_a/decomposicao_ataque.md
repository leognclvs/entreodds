# Decomposição do ataque do v0 (ligas de pontos corridos)

Conferência: recomposição x `attack_strength` do motor, diferença máxima = 4.44e-16.

Pesos normalizados do ataque: xG ponderado 35.3%, gols 29.4%, finalizações 2.4%, forma (pontos/2) 17.6%, contexto casa/fora 11.8%, posse 3.5%

Para um time exatamente médio, cada FATOR deveria valer 1,0 e o multiplicador de eficiência também.


## Times em jogos com_xg (n = 8524 times-jogo)
| parcela | peso | fator médio (ideal 1,0) | contribuição média | contribuição ideal | desvio da contribuição |
|---|---|---|---|---|---|
| xG ponderado | 0.3529 | 1.0034 | 0.3542 | 0.3529 | 0.0012 |
| gols | 0.2941 | 1.0016 | 0.2946 | 0.2941 | 0.0005 |
| finalizações | 0.0235 | 1.0003 | 0.0235 | 0.0235 | 0.0 |
| forma (pontos/2) | 0.1765 | 0.6861 | 0.1211 | 0.1765 | -0.0554 |
| contexto casa/fora | 0.1176 | 1.0105 | 0.1189 | 0.1176 | 0.0012 |
| posse | 0.0353 | 0.9942 | 0.0351 | 0.0353 | -0.0002 |
| soma ponderada | 1.0 | 0.9473 | 0.9473 | 1.0 | -0.0527 |
| × eficiência (0,8+0,5·conversão) |  | 0.8042 |  |  |  |
| ATAQUE FINAL |  | 0.7612 |  |  | -0.2388 |


## Times em jogos sem_xg (n = 1760 times-jogo)
| parcela | peso | fator médio (ideal 1,0) | contribuição média | contribuição ideal | desvio da contribuição |
|---|---|---|---|---|---|
| xG ponderado | 0.3529 | 0.0245 | 0.0086 | 0.3529 | -0.3443 |
| gols | 0.2941 | 1.0003 | 0.2942 | 0.2941 | 0.0001 |
| finalizações | 0.0235 | 0.8419 | 0.0198 | 0.0235 | -0.0037 |
| forma (pontos/2) | 0.1765 | 0.6847 | 0.1208 | 0.1765 | -0.0556 |
| contexto casa/fora | 0.1176 | 0.5125 | 0.0603 | 0.1176 | -0.0574 |
| posse | 0.0353 | 0.8466 | 0.0299 | 0.0353 | -0.0054 |
| soma ponderada | 1.0 | 0.5336 | 0.5336 | 1.0 | -0.4664 |
| × eficiência (0,8+0,5·conversão) |  | 0.8327 |  |  |  |
| ATAQUE FINAL |  | 0.4427 |  |  | -0.5573 |
