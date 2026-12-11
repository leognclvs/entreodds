# Rótulos de métricas em inglês no Studio (somente leitura; nada foi alterado)

Levantamento sobre os dados reais: 8.237 jogos com estatísticas (`event-stats`) e todas as linhas de `PlayerMatchStat`. O rótulo mostrado vem de `LABELS` em `apps/catalog/metrics.py`; quando a chave não está lá, o Studio usa o **nome em inglês do provedor** (times) ou a chave quebrada em palavras (jogadores). As listas fixas do Studio (`shared.ts`: métricas do Comparador, dos Rankings e dos Alertas) já estão todas em português. Só **4 chaves de times** e **8 de jogadores** (que viram número) aparecem em inglês.

## Times (tabela do Comparador, comparação com a liga, Rankings por chave, Alertas)
| Chave | Rótulo atual | Jogos | Tradução proposta |
|---|---|---:|---|
| `accurateThroughBall` | Through balls | 5.073 | Passes enfiados certos |
| `errorsLeadToGoal` | Errors lead to a goal | 1.560 | Erros que levaram a gol (igual a `errorLeadToAGoal`, que já está traduzida) |
| `kilometersCoveredOutfieldPlayers` | Distance covered by outfield players | 570 | Distância percorrida pelos jogadores de linha (km) |
| `penaltySaves` | Penalty saves | 266 | Pênaltis defendidos |

## Jogadores (tabela do Comparador e Rankings por chave)
| Chave | Rótulo atual | Linhas | Tradução proposta |
|---|---|---:|---|
| `keeperSaveValue` | Keeper save value | 9.502 | Valor das defesas do goleiro |
| `goalkeeperValueNormalized` | Goalkeeper value normalized | 8.189 | Índice do goleiro |
| `metersCoveredJoggingKm` | Meters covered jogging km | 1.976 | Distância em trote (km) |
| `metersCoveredWalkingKm` | Meters covered walking km | 1.976 | Distância caminhando (km) |
| `penaltyMiss` | Penalty miss | 471 | Pênaltis perdidos |
| `penaltyShootoutGoal` | Penalty shootout goal | 488 | Gols em disputa de pênaltis |
| `penaltyShootoutMiss` | Penalty shootout miss | 177 | Pênaltis perdidos em disputa de pênaltis |
| `penaltyShootoutSave` | Penalty shootout save | 88 | Pênaltis defendidos em disputa de pênaltis |

As chaves `statisticsType` e `ratingVersions` também não têm rótulo, mas **não são números** (o Studio as ignora), então não aparecem.

## Observações
- **Como aplicar (se aprovar):** acrescentar as 12 chaves ao dicionário `LABELS` (uma só mudança, só de rótulo, sem tocar em cálculo nem em dados). Vale também para as telas públicas, que usam o mesmo dicionário.
- **Percentuais e unidades:** "Duelos ganhos (%)" etc. já têm o "%" no nome; na revisão minimalista a unidade "por jogo" não é repetida nesses casos.
- A tradução de `accurateThroughBall` ("passe enfiado") e de `keeperSaveValue` ("valor das defesas") segue o uso comum no futebol e a descrição da fonte; se preferir termos diferentes, é só indicar.
