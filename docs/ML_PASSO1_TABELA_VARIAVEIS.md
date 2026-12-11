# Estudo de ML, passo 1: tabela de variáveis, cobertura e desvios reais (H85 a H90)

Gerado em 26/11/2026 por `backend-eo/experimentos/ml/passo1_variaveis.py` (saída em `ml/saida_passo1.json`). **Nenhum candidato foi treinado.** Regra comum: toda variável de um jogo usa só jogos com **data ≤ data do jogo − 1 dia** (auditoria do passo 0 aprovada); estatística ausente fica vazia, nunca zero (H82).

## 1. Variáveis, de onde vêm e cobertura
Pool de avaliação = blocos O1 a O3 (4.853 jogos; liga 2.724, misto 1.395, copa 734).

| Grupo | Variável | Definição | Fonte | Cobertura | Observação |
|---|---|---|---|---|---|
| Força | `elo_c`, `elo_e`, `elo_f` | probabilidades 1X2 da Elo compartilhada (casa, empate, fora) | `etapab_elo_todos` (CSV) | 7.981 jogos (todo o histórico com ids); 100% do pool | já walk-forward com 1 dia de atraso (a confirmar na paridade, passo 2) |
| Força | `pl_lh`, `pl_la` | λ do Poisson-liga | `etapav1_lambdas` (pool) / `etapab_lambdas` (6.555 jogos) | 100% do pool; 72% fora dele | simples de recalcular para todo o histórico |
| Força | `lh__v1`, `la__v1` | λ da v1 (ataque, defesa, mando) | `etapav1_lambdas` | **só o pool (4.853 jogos, 2025-08-01 a 2026-10-04)** | **ACHADO:** não há v1 antes do bloco O1, então um candidato treinado antes de O1 não vê a v1 nos jogos de treino. Saídas: recalcular a v1 no walk-forward de todo o histórico (passo 2, ≈ 0,05 s por ajuste) ou treinar só dentro de O1 a O3 |
| Força | `v0_lh`, `v0_la` | λ do v0 atual | `etapav1_lambdas` | 72% do pool (exige 2 jogos anteriores na temporada) | uso descritivo e como variável opcional |
| Forma | `pts5`, `gf5`, `ga5` | média de pontos, gols pró e contra nos últimos 5 jogos (qualquer competição) | `partidas.csv` | 96,7% (liga do pool) | não tem versão só em casa ou só fora ainda (passo 2) |
| Calendário | `rest` | dias desde o último jogo (máx. 30) | `partidas.csv` | 96,7% | |
| Calendário | `n_prior` | jogos anteriores conhecidos do time | `partidas.csv` | 100% | |
| Calendário | tipo da competição, mando | liga, misto ou copa; casa/fora | `tipos_competicao.csv` | 100% | |
| Estatística | `xgf5` | média de xG dos últimos 5 jogos **com xG** (mínimo 2) | `partidas.csv` + `xg_status.csv` | **82,1%** (liga do pool); 64,9% no histórico | xG ausente em 31,4% dos jogos; nunca vira zero |
| Estatística | `shots5` | idem para chutes (ambos os lados 0 = ausente) | `partidas.csv` | **86,2%** | |
| Estatística (a fazer) | posse, escanteios, faltas, passes, cartões | mesma regra | `partidas.csv` | 80,7% a 87,1% por jogo | entram no passo 2 se a tabela básica não bastar |
| Falta | lesões, escalação provável, clima, importância, odds | | não existem hoje | 0% | limitação registrada (odds: H80) |

## 2. Desvios reais e tamanhos mínimos (nível 0,05/8 = 0,00625; poder 80%)
**Método:** nenhum candidato existe ainda, então o desvio por jogo vem da diferença de perda entre dois modelos competentes já existentes (proxy). 1X2: Elo contra o 1X2 da v1 (matriz de Poisson); placar, Over 2,5 e Ambos Marcam: v1 contra Poisson-liga. Um candidato de ML recebe Elo, v1 e Poisson-liga como entradas, então tende a diferir **menos** da referência: o proxy é **conservador** (n maior). Matriz de Poisson independente, 0 a 10 gols, sem normalização (por isso o desvio do placar pode diferir do lacrado).

| Mercado (liga, n = 2.724) | Média da diferença | **Desvio por jogo** | Suposição do plano | Ganho mínimo | **n mínimo (8 testes)** | n mínimo (4 testes) | Poder com 2.724 |
|---|---|---|---|---|---|---|---|
| 1X2 (log loss) | −0,0088 | **0,203** | 0,10 | 0,010 | **≈ 5.270** | ≈ 4.590 | 44% |
| Placar exato (log loss) | −0,0511 | **0,357** | 0,23 | 0,020 | **≈ 4.070** | ≈ 3.550 | 58% |
| Over 2,5 (Brier) | −0,0024 | **0,054** | 0,05 | 0,003 | **≈ 4.180** | ≈ 3.650 | 56% |
| Ambos Marcam (Brier) | +0,0001 | **0,045** | 0,05 | 0,003 | **≈ 2.890** | ≈ 2.520 | 77% |

Com todos os tipos (n = 4.853): 1X2 ≈ 6.030, placar ≈ 5.770, Over 2,5 ≈ 4.790, Ambos Marcam ≈ 3.520 (poder 68%, 71%, 81%, 93%). Desvios por bloco da liga (O1/O2/O3): 1X2 0,190/0,207/0,206; placar 0,351/0,335/0,372; Over 2,5 0,046/0,041/0,064; Ambos Marcam 0,040/0,040/0,050 (estáveis entre blocos). Sanidade: a média v1 contra Poisson-liga no placar (−0,051) é compatível com o lacrado (−0,044).

**Conclusão:** com os desvios reais (maiores que os supostos), **o desenvolvimento não tem poder para os 8 testes confirmatórios** (44% a 77%). O desvio do placar (0,357) é maior que o 0,23 do lacrado, e o do 1X2 (0,203) é o dobro do suposto. Se o desvio do candidato contra a referência for parecido, os 8 testes provavelmente dariam "inconclusivo" mesmo com ganho real. Opções para o usuário decidir estão na H88.
