# Resultado da triagem de ML no desenvolvimento (pré-registro v2, H105)

**A triagem só descarta; nada aqui aprova um modelo, e nenhum candidato vai ao site.** Jogos de liga dos blocos O1 a O3 decidem; diferença = perda do candidato − perda da referência (**negativa = candidato melhor**).

## 1. Execução
- Uma única execução em 27/11/2026, 13:15 a 13:17 (**141 s**), commit `2ddf2dd`, depois de conferidos os hashes do pré-registro v2 (conferência independente e a do próprio código).
- 6.907 jogos; excluído por placar inválido: `48111b11-6cad-4a7a-b8a6-474896030668` (O2, misto).
- `saida_triagem.json` SHA-256 `5b922c72188fe5fd33f47b0994d991fb44b0edd230b1d7e758bbc782edf247a1`; `triagem_previsoes.csv` (não versionado) `f3507396ee47c53148b5ffe83a3021f6778a0712422c5abd1ff6c589a92e442d`.

## 2. Integridade e vazamento (D4)
- 1º período de O2 (2026-02-01 a 2026-03-03, 302 jogos): embaralhar os resultados do futuro mudou as previsões em **0.0** (exigido: zero); controle positivo (embaralhar o treino) mudou 3,7103; controle negativo (vazar 7 dias) mudou 0,9398. **Aprovada: sim.**
- Em cada um dos re-treinos o código conferiu que nenhum jogo do treino tinha data ≥ início do período − 1 dia e que nenhum jogo avaliado estava no treino.
- Re-treinos: 16 (todos avaliados); treino de 1.999 a 6.756 jogos.

## 3. Decisão por par (jogos de liga, n = 2.724)
| Par (candidato × mercado) | Referência | Diferença | IC95% | Blocos favoráveis | Critérios acionados | Decisão |
|---|---|---|---|---|---|---|
| C-LR × 1X2 | Elo | −0,0032 | [−0,0128; +0,0064] | 2 de 3 | nenhum | **não descartado** |
| C-GB × 1X2 | Elo | −0,0006 | [−0,0093; +0,0082] | 2 de 3 | nenhum | **descartado** (pela sensibilidade S1) |
| C-LR × Placar exato | v1 | +0,0066 | [−0,0028; +0,0157] | 0 de 3 | D2 | **descartado** |
| C-GB × Placar exato | v1 | +0,0111 | [+0,0030; +0,0196] | 0 de 3 | D2 | **descartado** |
| C-LR × Over 2,5 | v1 | +0,0010 | [−0,0013; +0,0034] | 1 de 3 | D2, D3 | **descartado** |
| C-GB × Over 2,5 | v1 | +0,0021 | [+0,0001; +0,0040] | 0 de 3 | D2, D3 | **descartado** |
| C-LR × Ambos Marcam | Poisson-liga | +0,0015 | [−0,0007; +0,0037] | 1 de 3 | D2, D3 | **descartado** |
| C-GB × Ambos Marcam | Poisson-liga | +0,0007 | [−0,0011; +0,0025] | 0 de 3 | D2, D3 | **descartado** |

## 4. Por bloco (diferença e IC95%)
| Par | O1 (581) | O2 (801) | O3 (1.342) |
|---|---|---|---|
| C-LR × 1X2 | −0,0094 [−0,0299; +0,0110] | +0,0007 [−0,0163; +0,0180] | −0,0029 [−0,0162; +0,0109] |
| C-GB × 1X2 | +0,0080 [−0,0149; +0,0315] | −0,0068 [−0,0205; +0,0071] | −0,0006 [−0,0120; +0,0112] |
| C-LR × Placar exato | +0,0103 [−0,0061; +0,0271] | +0,0142 [−0,0080; +0,0344] | +0,0005 [−0,0117; +0,0121] |
| C-GB × Placar exato | +0,0096 [−0,0076; +0,0262] | +0,0071 [−0,0084; +0,0212] | +0,0142 [+0,0033; +0,0261] |
| C-LR × Over 2,5 | +0,0029 [−0,0008; +0,0061] | +0,0047 [+0,0007; +0,0087] | −0,0020 [−0,0059; +0,0019] |
| C-GB × Over 2,5 | +0,0034 [−0,0008; +0,0075] | +0,0026 [−0,0004; +0,0059] | +0,0012 [−0,0018; +0,0042] |
| C-LR × Ambos Marcam | +0,0027 [−0,0018; +0,0074] | +0,0035 [−0,0010; +0,0080] | −0,0002 [−0,0031; +0,0027] |
| C-GB × Ambos Marcam | +0,0003 [−0,0030; +0,0035] | +0,0006 [−0,0021; +0,0033] | +0,0010 [−0,0021; +0,0041] |

## 5. Calibração, perdas médias e outros tipos de competição
| Par | Calibração candidato / referência | Perda candidato / referência | Diferença em misto | Diferença em copa | Desvio por jogo |
|---|---|---|---|---|---|
| C-LR × 1X2 | ECE 0,0164 / 0,0151 | 1,0486 / 1,0518 | −0,0012 | −0,0083 | 0,2505 |
| C-GB × 1X2 | ECE 0,0173 / 0,0151 | 1,0512 / 1,0518 | −0,0062 | −0,0007 | 0,2286 |
| C-LR × Placar exato | razão de gols 0,9928 / 0,9878 | 3,0111 / 3,0044 | +0,0294 | −0,0006 | 0,2448 |
| C-GB × Placar exato | razão de gols 0,9797 / 0,9878 | 3,0156 / 3,0044 | +0,0318 | −0,0005 | 0,2104 |
| C-LR × Over 2,5 | ECE 0,0329 / 0,0187 | 0,2432 / 0,2422 | +0,0032 | +0,0049 | 0,0628 |
| C-GB × Over 2,5 | ECE 0,0349 / 0,0187 | 0,2443 / 0,2422 | +0,0040 | −0,0001 | 0,0517 |
| C-LR × Ambos Marcam | ECE 0,0411 / 0,0301 | 0,2446 / 0,2431 | +0,0030 | −0,0027 | 0,0580 |
| C-GB × Ambos Marcam | ECE 0,0409 / 0,0301 | 0,2438 / 0,2431 | +0,0006 | −0,0020 | 0,0491 |

- Rede neural (termômetro, 1X2): +0,1377 em liga contra a Elo (muito pior nos três blocos).
- RPS do 1X2 em liga (descritivo): C-LR 0,2183, C-GB 0,2197, Elo 0,2197.

## 6. Hiperparâmetros escolhidos (só com o passado)
| Bloco | C do C-LR (1X2 / Over / Ambos / placar) | Profundidade do C-GB (1X2 / placar) | alpha da rede |
|---|---|---|---|
| O1 | 0.01 / 0.01 / 0.01 / 0.01 | 3 / 3 | 0.001 |
| O2 | 0.01 / 0.01 / 0.01 / 0.01 | 2 / 3 | 0.001 |
| O3 | 0.01 / 0.1 / 0.01 / 0.01 | 3 / 2 | 0.01 |

## 7. Sensibilidade pré-registrada: treino só com linhas `hp_so_passado` (O2 e O3)
Regra: compara-se o descarte da rodada principal restrita a O2+O3 com o da rodada limpa; se diferir, vale a limpa. Com 2 blocos, D2 exige sinal favorável nos 2.

| Par | Principal O2+O3: diferença; critérios | Limpa O2+O3: diferença; critérios | Decisão mudou? |
|---|---|---|---|
| C-LR × 1X2 | −0,0015; D2, D3 | +0,0010; D2, D3 | não |
| C-GB × 1X2 | −0,0029; nenhum | +0,0017; D2 | **sim: vale a limpa** |
| C-LR × Placar exato | +0,0056; D2 | +0,0179; D2 | não |
| C-GB × Placar exato | +0,0116; D2 | +0,0254; D1, D2 | não |
| C-LR × Over 2,5 | +0,0005; D2 | +0,0033; D2, D3 | não |
| C-GB × Over 2,5 | +0,0017; D2, D3 | +0,0042; D1, D2, D3 | não |
| C-LR × Ambos Marcam | +0,0012; D2 | +0,0017; D2 | não |
| C-GB × Ambos Marcam | +0,0009; D2 | +0,0021; D2, D3 | não |

Períodos da rodada limpa: 9, todos avaliados; treino de 745 a 4.757 jogos.

## 8. Descartados e finalistas
- **D1** (piora provada em 2 ou mais blocos): nenhum par na rodada principal.
- **D2** (sem ganho que valha um lacrado): C-LR × Placar exato; C-GB × Placar exato; C-LR × Over 2,5; C-GB × Over 2,5; C-LR × Ambos Marcam; C-GB × Ambos Marcam.
- **D3** (calibração pior): C-LR × Over 2,5; C-GB × Over 2,5; C-LR × Ambos Marcam; C-GB × Ambos Marcam.
- **D4** (integridade): nenhuma falha; a rodada é válida.
- **Sensibilidade:** C-GB × 1X2 sobrevivia na rodada principal e é **descartado** pela versão limpa.
- **Finalista (1):** **C-LR no 1X2** (contra a Elo). Nenhum finalista em placar, Over 2,5 ou Ambos Marcam.

## 9. O que isso significa, em termos simples
- **O machine learning não melhorou o placar exato, o Over 2,5 nem o Ambos Marcam.** Nos três, os dois candidatos ficaram iguais ou piores que a referência, e os binários também ficaram menos calibrados.
- **No 1X2 sobrou um candidato, com evidência muito fraca.** A regressão logística ficou −0,0032 melhor que a Elo, com intervalo que inclui zero ([−0,0128; +0,0064]); é cerca de um terço do ganho mínimo de interesse (−0,010). Ela passou porque o sinal foi favorável em 2 dos 3 blocos, e a regra só descarta por D2 quando o ganho é pequeno **e** o sinal é favorável em menos de 2.
- **Ressalva forte:** olhando só O2+O3 (na rodada principal e na limpa), o próprio C-LR × 1X2 **seria descartado** (D2, D3 na principal; D2, D3 na limpa). Pela regra mecânica escrita, como as duas concordam, nada muda e vale o veredito dos 3 blocos; mas a sobrevivência dele **depende do bloco O1**, justamente o que a versão limpa não consegue testar.
- Sobreviver à triagem **não é ser aprovado**. A escolha de um finalista entre vários pares também puxa a estimativa para o lado otimista.
- **Tamanho de um lacrado:** com o desvio medido (0,2505), detectar o ganho mínimo do plano (−0,010) com 80% de poder pede **≈ 4.924 jogos de liga**. Se o ganho verdadeiro for o observado (−0,0032), seriam **≈ 47.457** jogos.
