# Backtest — como rodar, o que cada métrica significa e como ler os resultados

> Estado: **Etapa (a)** concluída (24/11/2026). Mede o motor atual ("v0") e dois baselines. As versões corrigida e unificada entram nas etapas seguintes, usando a mesma infraestrutura.

## 1. O que é um backtest walk-forward

Para cada partida já jogada, em ordem de data, o modelo prevê **usando só o que se sabia antes daquele jogo**, e depois comparamos a previsão com o resultado real. É a forma honesta de medir um modelo de previsão: o resultado nunca "vaza" para a previsão.

Garantias do nosso backtest:

| Garantia | Como é assegurada |
|---|---|
| Só passado | O v0 usa jogos da mesma competição e temporada com data **estritamente anterior** (`bisect_left` sobre as datas). Dois jogos no mesmo instante nunca se enxergam. |
| Baseline de frequência só passado | As contagens só são atualizadas **depois** de prever todos os jogos de um mesmo instante. |
| Sem otimização | Nesta etapa o v0 usa os pesos **fixos** que já estão no banco. Nada foi ajustado olhando resultados. Nas etapas seguintes, pesos e hiperparâmetros só serão escolhidos com dados anteriores ao período de teste. |
| Provado por teste | `tests_experimentos.py` inclui um teste de "mutação do futuro": troca os resultados posteriores ao jogo-alvo por valores absurdos e exige que a previsão não mude. |
| Fidelidade ao motor real | `verificar_paridade.py` compara o v0 offline com `gerar_previsao_partida` rodando no banco: diferença máxima **0,0** em 59 jogos sorteados (e 21 casos em que os dois devolvem "sem previsão"). |

**Limitação conhecida:** o corte é `data < data do jogo` (igual ao serviço real). Um jogo da mesma liga que começou menos de ~2 h antes ainda pode estar em andamento. Efeito mínimo, mas registrado.

## 2. Como rodar (tudo offline, exceto a extração)

De dentro de `backend-eo/`:

```bash
# 1) Extrai os dados do Neon para arquivos locais. SOMENTE LEITURA (sessão read-only). Rodar 1 vez.
venv\Scripts\python experimentos\extrair_dados.py

# 2) Prova de paridade v0 offline x motor real (lê o banco; grava experimentos/dados/config_v0.json)
venv\Scripts\python experimentos\verificar_paridade.py 80

# 3) Backtest (~15 s). Usa o Python do sistema com numpy, pandas e pyarrow
python experimentos\backtest_v0.py

# 4) Métricas, bootstrap e calibração (~1 min)
python experimentos\avaliar_v0.py
python experimentos\resumo_etapa_a.py          # tabelas legíveis em resultados/etapa_a/resumo.md
python experimentos\analises_complementares.py # viés de gols, com/sem xG e média macro
python experimentos\decompor_vies_ataque.py    # decomposição do ataque (B2)

# 5) Testes da infraestrutura (22 testes, <1 s)
python experimentos\tests_experimentos.py
```

Versões usadas: Python 3.14, numpy 2.3.4, pandas 2.3.3, pyarrow 24.0.0. Semente-base do bootstrap: `20261124`.

Onde ficam as coisas:

| Pasta/arquivo | Conteúdo | Versionado? |
|---|---|---|
| `experimentos/dados/` | Extração do Neon e previsões (CSV/Parquet) | **Não** (grande e regenerável) |
| `experimentos/resultados/etapa_a/` | Tabelas de métricas e relatórios | **Sim** |
| `experimentos/tipos_competicao.csv` | Classificação manual liga/misto/copa | **Sim** (a confirmar) |

## 3. As métricas (explicadas sem estatística)

Em todas, **menor é melhor**.

- **Brier**: erro quadrático médio da probabilidade. Se você diz "70% de chance" e acontece, o erro é (1−0,7)² = 0,09; se não acontece, (0−0,7)² = 0,49. No 1X2 soma-se o erro das 3 classes. Referências: prever 1/3 para tudo dá **0,667**; um modelo "perfeito" dá 0.
- **Log loss**: −ln(probabilidade que você deu ao que aconteceu). Pune muito dizer "quase impossível" para algo que ocorre. Prever 1/3 para tudo dá **1,0986** (= ln 3).
- **RPS** (ranked probability score): como o Brier, mas respeita a **ordem** Casa < Empate < Fora. Errar dizendo "casa" quando foi "fora" dói mais do que errar por "empate". É a métrica mais adequada para 1X2.
- **Acerto**: % de vezes em que o resultado mais provável ocorreu (nos binários, o lado com mais de 50%). Intervalo de **Wilson**.
- **Placar exato**: log loss da probabilidade dada ao placar que ocorreu, e acerto do placar mais provável (top-1) e dos 3 mais prováveis (top-3).

### Baselines (o que o modelo precisa superar)

| Baseline | O que faz |
|---|---|
| **igual** | 1/3 em cada resultado do 1X2; 50% nos mercados sim/não; 1/121 para cada placar de 0 a 10 gols. |
| **freq_liga** | Frequência histórica **da própria competição** (inclui temporadas anteriores), só com jogos anteriores ao jogo, suavizada por Laplace: `p = (k + 1) / (n + m)`. Sem passado, vira exatamente "igual". |

O baseline de frequência para o **placar exato** sofre da suavização sobre 121 células (com poucos jogos fica quase uniforme), então é um adversário fraco nesse mercado. Veja `RELATORIO_ETAPA_A.md`.

### Incerteza

- Cada média tem **IC 95% por bootstrap** (2.000 reamostragens de partidas, semente fixa por grupo).
- As comparações com baseline são **pareadas**: diferença jogo a jogo (`v0 − baseline`), com IC. **Negativa = v0 melhor.** Selo ✔ quando o IC inteiro é negativo (melhor com evidência), ✘ quando o IC inteiro é positivo (pior com evidência), ~ quando o IC contém 0 (sem evidência).
- Limitação: o bootstrap trata partidas como independentes; jogos da mesma rodada têm correlação leve, então os ICs podem estar **ligeiramente estreitos**.

### Tamanho mínimo de amostra para publicar (regra desta etapa, sujeita à sua aprovação)

| n (previsões avaliadas) | Classe | Como tratar |
|---|---|---|
| ≥ 300 | `publicavel` | Pode-se tirar conclusão. IC95 de uma taxa perto de 50% tem ±5,7 p.p. |
| 100 a 299 | `indicativo` | Só como sinal. ±10 a ±5,7 p.p. |
| < 100 | `amostra_insuficiente` | **Sem conclusão.** |

## 4. Como ler a curva de calibração

`calibracao.csv` agrupa as previsões em faixas de 10% (0–10%, 10–20%, …). Para cada faixa mostra `prob_media` (o que o modelo disse), `freq_observada` (o que aconteceu) e o IC de Wilson. **Modelo bem calibrado: as duas colunas são parecidas.** Exemplos de leitura:

- Faixa 0,40–0,50 com `prob_media` 0,45 e `freq_observada` 0,46: **bem calibrada**.
- Faixa 0,0–0,1 com `prob_media` 0,07 e `freq_observada` 0,53 (caso real do Over 2,5 no v0): o modelo diz "só 7% de chance" e acontece em mais da metade das vezes: **muito mal calibrado**.
- Faixas com `n < 30` são marcadas (`faixa_com_amostra_pequena`) e não devem ser interpretadas.
- Para o 1X2, a calibração é calculada "um contra o resto" (`linha` 0 = casa, 1 = empate, 2 = fora).

## 5. Conjuntos avaliados

- **todas**: todas as partidas em que o v0 consegue prever (≥ 2 jogos anteriores de cada time, regra do código atual).
- **estavel**: subconjunto em que cada time tem ≥ 6 jogos anteriores (reduz o ruído do começo de temporada).
- **Tipos**: `liga` (pontos corridos), `misto` (grupos + mata-mata) e `copa` (mata-mata), por `tipos_competicao.csv`. O campo `Competition.format` do banco **não foi usado** porque está como "liga" em todas as competições.
- **Mercados**: 1X2; Over/Under de 0,5 a 3,5; Ambos Marcam; gols por time (0,5, 1,5, 2,5); placar exato; escanteios (8,5, 9,5, 10,5) e cartões amarelos (2,5, 3,5, 4,5).
- **Dados limitados:** escanteios e cartões só são avaliados em competição+temporada com ≥ 90% dos jogos com valor diferente de zero (`COBERTURA_MINIMA`). Os demais ficam fora e marcados no CSV de qualidade (`portao_escanteios`, `portao_cartoes`).


---

## 6. Etapa (b): v0-corrigida, escala e baselines fortes

Scripts novos (de `backend-eo/`, com o Python do sistema):

```bash
python experimentos\xg_regra.py          # regra do xG: gera dados/xg_status.csv e resultados/etapa_b/xg_regra.md
python experimentos\backtest_b.py        # λ de todas as variantes + baselines (~5 s)
python experimentos\avaliar_b.py         # tabelas com IC95 e cobertura (~25 s)
python experimentos\viabilidade_copas.py # viabilidade do rating compartilhado (só mede)
python experimentos\tests_etapa_b.py     # 15 testes (inclui ausência de vazamento)
```

**Variantes** (`backtest_b.variantes()`): `v0`; `iso_B1..B5` (v0 + uma correção); `c1..c6` (acumuladas na ordem B1, B2a, B2b, B3, B4, B5); `v0+E_*` e `c6+E_*` (fator de escala). O motor real não é alterado: a v0-corrigida está em `experimentos/v0c.py` e, com todas as chaves desligadas, reproduz o v0 (diferença < 1e-12).

**Baselines novos:** *Poisson-liga* (média de gols de mandante e visitante da competição em jogos anteriores, shrinkage de 10 jogos para a média global) e *Elo* (rating por time compartilhado entre competições; K e mando escolhidos online).

**Escolha online de hiperparâmetros** (`baselines_b.escolher_online`): para o jogo *i*, a configuração de menor perda acumulada nos jogos com data <= data_i − 1 dia. Nunca olha o próprio jogo nem o futuro (teste de mutação do futuro). Sem passado, usa o padrão.

**Cobertura:** toda tabela traz `cobertura_%` (jogos com previsão ÷ jogos encerrados com nomes válidos). Todas as variantes usam o mesmo conjunto (regra de >= 2 jogos de cada time).

**Jogos com nome de time vazio** são excluídos da avaliação (não há como identificar os times; `'' == ''` os fazia "se prever" entre si).

**Colunas Δ:** `Δ… vs v0` (contra o motor atual) e `Δ… vs anterior` (ganho do último passo acumulado). Selo ✔/✘/~ como na etapa (a).


---

## 7. v1: protocolo walk-forward com validação temporal aninhada e conjunto lacrado

```bash
python experimentos\backtest_v1.py   # seleção aninhada + v1 + 8 ablações + baselines (~14 min; grade de 288 pontos)
python experimentos\avaliar_v1.py    # tabelas com IC95, macro, por liga, ECE, ablação e cobertura (~1 min)
python experimentos\tests_v1.py      # 14 testes
```

- **Só desenvolvimento:** todo código da v1 carrega dados por `lacrado.carregar_dev()`, que **descarta os jogos com início >= 2026-10-05** logo na leitura. A integridade do conjunto lacrado (1.073 jogos e hash SHA-256) é verificada a cada execução. **Os parquets das Etapas (a) e (b) cobrem o período lacrado e não devem ser usados no desenvolvimento da v1.**
- **Refit diário** nos dias com jogos, treinando só com jogos iniciados >= 3 h antes do início do dia.
- **Blocos externos:** O1 = 2025-08-01..2026-02-01, O2 = 2026-02-01..2026-07-01, O3 = 2026-07-01..2026-10-05. **Seleção:** na janela imediatamente anterior a cada bloco (O1: 2025-02-01..2025-08-01; O2: O1; O3: O2), com a média do log loss do placar exato. Assim os hiperparâmetros de um bloco nunca veem dados do próprio bloco.
- **Ablações:** cada uma mantém os hiperparâmetros escolhidos do bloco e desliga **um** componente (decaimento, prior da temporada anterior, rating compartilhado, shrinkage, xG, ancoragem do total, mando por competição).
- **Baselines** (recalculados só com desenvolvimento): v0, v0-corrigida final (B1+B2a+B3+B4+B5), Poisson-liga, Elo e **híbrido** (1X2 do Elo; totais e placar do Poisson-liga), que é o plano B.
- **Metas** (docs/DECISOES.md, F2) avaliadas na **média macro das ligas publicáveis** (n >= 300 no pool) **e por liga**: `macro.csv`, `por_competicao.csv`, `ece.csv`.
- **Cobertura:** `cobertura_minimo_jogos.csv` mostra a v1 com mínimo de 0, 2, 4, 6 e 8 jogos de cada time (qualquer competição) por tipo de competição, ao lado de Elo e Poisson-liga na mesma amostra.


---

## 8. Etapa (c): como rodar e ler

```bash
python experimentos\backtest_c.py    # λ da versão simples, descanso (bruto e centrado), mando por competição em copas/mistos (~1 min)
python experimentos\avaliar_c.py     # R8 (Dixon-Coles, descanso, recalibração), candidatos, ensaio da R1, flags (~2 min)
python experimentos\tests_c.py       # 14 testes
```

- **Hiperparâmetros:** os mesmos por bloco da v1 (`resultados/etapa_v1/hiperparametros_escolhidos.json`), sem nova seleção (grade e procedimento congelados, R5).
- **R8** (`resultados/etapa_c/r8_*.csv`): cada componente é comparado, em pares, com a versão sem ele nas ligas do pool; entra só se o ΔLogLoss do placar (ou o ΔBrier do mercado, para a recalibração) tem IC95 inteiro < 0 e nenhum controle piora com evidência.
- **Recalibração:** aplicada online em `avaliar_c.AvalC.recal_mercado`; a coluna "linhas ativas" mostra em quantas previsões o calibrador já existia.
- **Ensaio da R1** (`ensaio_R1_desenvolvimento.csv`): aplica a regra de decisão aos dados de desenvolvimento só como ensaio; **não decide nada**.
- **Rodada com defeito** (`rodada_com_defeito_de_condicionamento/`): mantida só por transparência; **não usar**.


---

## 9. Abertura do conjunto lacrado (script pronto; NÃO executado)

```bash
python experimentos\poder_lacrado.py                      # poder esperado (só desenvolvimento)
python experimentos\selecionar_hp_final.py                # hiperparâmetros do bloco final (só desenvolvimento)
python experimentos\abrir_lacrado.py --simular            # ensaio (dados de desenvolvimento, corte fictício 2026-09-01)
python experimentos\tests_abertura.py                     # 15 testes (nenhum abre o lacrado)
python experimentos\abrir_lacrado.py --confirmar-abertura # REAL e irreversível: só com autorização do usuário
```

- O relatório da abertura traz, **por tipo** (liga, misto, copa): as três condições da R1, o veredito, e as métricas de C1 e do híbrido (C4, secundário); o **veredito global** (ligas); o **n por competição** (quase todas ficam como "amostra insuficiente": leitura descritiva); e as flags de confiança.
- **Regra do inconclusivo** (misto e copa): se 1,96 × EP observado do Δ de Brier (C1 − Elo) > |Δ de desenvolvimento|, o tipo é inconclusivo e o padrão é o híbrido.


---

## 10. Etapa (d): como rodar e ler (escanteios e cartões; desenvolvimento)

```bash
python experimentos\tests_d.py                    # 15 testes (distribuição, gradiente, sem vazamento, regras de dados)
python experimentos\backtest_d.py escanteios      # ~10 min: toda a grade, walk-forward semanal (grava dados\etapa_d_escanteios.pkl, ignorado)
python experimentos\backtest_d.py cartoes
python experimentos\avaliar_d.py                  # seleção por bloco (só o bloco anterior), métricas e relatórios em resultados\etapa_d\
python experimentos\efeitos_d.py                  # tamanho dos efeitos e cobertura por competição-temporada
```
- **Somente leitura** de `dados/partidas.csv`. Nada é gravado no banco; a coleta não é tocada.
- **Blocos:** O1 2025-08-01..2026-02-01, O2 ..2026-07-01, O3 ..2026-10-05, O4 ..2026-12-01; hiperparâmetros de cada bloco escolhidos **só com o bloco imediatamente anterior** (log score do total). Jogos com data ≥ 2026-12-01 são descartados na leitura.
- **Como ler:** Δ negativo = melhor que a referência (B1, média da liga em NB). ✔ = IC95 inteiro abaixo de 0; ✘ = inteiro acima; ~ = contém 0 (empate).
