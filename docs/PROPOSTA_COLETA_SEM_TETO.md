# Proposta: coleta sem teto fixo de pedidos (H64) — NÃO APLICADA

Preparada em 26/11/2026, **somente leitura**. **Não altera nenhum arquivo da coleta** e só pode ser aplicada **depois que a execução 280 terminar e com autorização expressa do usuário**. A coleta continua só com autorização expressa.

## 1. Onde estão os tetos hoje (3 lugares)
| Arquivo | Teto | Efeito |
|---|---|---|
| `coleta/ciclo.py` (`preparar`) | `--max-requests 250` no dry-run e `teto = min(teto_regra, 250)` | cada rodada de uma liga para em **250 pedidos** (parcial) e é repetida; é o "teto de 250" |
| `coleta/rodar_historico.py` | `TETO = {"a": 3200, "b": 3200, "c": 2000, "d": 6000}` | teto fixo por série para as 16 ligas históricas |
| `coleta/rodar_grupos.py` | `teto = ceil(pedidos_max × 1,25 + 10)` | já é derivado do pior caso; **não tem o 250** |
| `coleta/coletar_lacuna.py` | `--max-requests N` obrigatório | para limpo ao atingir N (parcial) |

## 2. Mudança proposta (descrita, não aplicada)
1. **`ciclo.py`:** trocar `teto = min(teto_regra, 250)` por `teto = teto_regra` (o mesmo cálculo do `rodar_grupos.py`: `ceil(pior caso × 1,25 + 10)`), e o dry-run de preparação passa a usar um `--max-requests` grande só para listar; `parcial_esperado` deixa de existir (ou só compara com o tempo). Efeito: uma passada por liga em vez de várias.
2. **`rodar_historico.py`:** trocar o dicionário `TETO` por um teto **derivado do dry-run de cada liga** (como no `rodar_grupos.py`), com a opção `--sem-teto` para dispensar o limite de pedidos. Para as ligas históricas ainda sem rodadas no banco (sem estimativa), manter um teto de segurança alto por série (estimado abaixo) ou usar o limite de **tempo**.
3. **`coletar_lacuna.py`:** aceitar `--sem-teto` (equivale a um limite de pedidos infinito), **mantendo** `--max-minutes` como proteção (o usuário pode pedir tempo ilimitado também).

## 3. O que NÃO muda (salvaguardas mantidas)
- **Parada em 403/429:** continua imediata e sem nova tentativa (`PageBlocked`).
- **Ritmo progressivo:** `--pausa`, `--pausa-lote`, `--pedidos-por-lote` e a regra de desaceleração por lentidão (média > 8 s/pedido) intactos.
- **Diário write-ahead, guarda de DDL, regra de proteção de eventos/jogadores, cópia pré-coleta e trava local:** intactos.
- **Teste de 1 pedido antes de começar** e **espera do fim do bloqueio registrado:** intactos.
- **Relatório novo:** `ciclo.py preparar` e o resumo final passam a imprimir, por liga, `pedidos estimados (pior caso)`, `teto antigo (250)`, `pedidos a mais por causa da remoção do teto`, e o total do lote.

## 4. Quantos pedidos a mais (estado de 26/11/2026, durante a execução 280)
Cálculo: pior caso = 2 + nº de rodadas + 7 × (partidas encerradas sem leitura de detalhes + agendadas já vencidas); teto derivado = ⌈pior caso × 1,25 + 10⌉. Das **68 ligas rastreadas**, só **5** teriam teto derivado acima de 250:

| Liga (ativa?) | Rodadas | A ler | Vencidas | Pior caso | Teto derivado | Pedidos a mais que 250 |
|---|---:|---:|---:|---:|---:|---:|
| regionalliga-nord-2627 (não) | 34 | 108 | 8 | 848 | 1.070 | 820 |
| dfb-pokal-2425 (não) | 6 | 40 | 0 | 288 | 370 | 120 |
| efl-league-one-2627 (sim) | 46 | 0 | 27 | 237 | 307 | 57 |
| copa-del-rey-2627 (sim) | 8 | 0 | 28 | 206 | 268 | 18 |
| brasileirao-serie-a-2025 (não; em coleta agora) | 38 | 10 | 13 | 201 | 262 | 12 |
| **Total** | | | | | | **1.027** |

Observações: (a) os números mudam à medida que a execução 280 avança; (b) as **16 ligas históricas** (Séries A–D 2022 a 2025) ainda não têm rodadas no banco, então não há estimativa por liga; pela ordem de grandeza (7 pedidos por partida: A e B ≈ 380 partidas ≈ 2.700 pedidos; C ≈ 220 partidas ≈ 1.600; D ≈ 600 partidas ≈ 4.300) os tetos fixos atuais (3.200, 3.200, 2.000 e 6.000) **não são o fator limitante**, então remover o teto **não aumentaria** o volume dessas ligas, só retira a proteção contra um volume inesperado (estimativa, não medição).

## 5. Condições para aplicar
1. Execução 280 (e qualquer outra coleta) terminada; nenhum processo de coleta rodando.
2. Autorização expressa do usuário para a mudança **e** para uma nova coleta.
3. Testes de `coleta/tests_ritmo.py` e `tests_diario.py` rodados; teste novo para `--sem-teto` e para o relatório de pedidos a mais.
4. Primeiro uso em **dry-run** (sem pedidos HTTP) para conferir o relatório; só então uma liga pequena.
