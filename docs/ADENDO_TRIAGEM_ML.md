# Adendo ao plano de ML: o desenvolvimento é TRIAGEM, com critérios de descarte (H91)

Escrito em 26/11/2026, **antes de qualquer candidato ser treinado**. Este adendo **não altera o plano nem o hash da H83** (`92d6527c…6213`); ele fixa como o desenvolvimento será usado. Ele fica protegido pelo hash registrado na H91.

## 1. Regra geral
- **Nenhum candidato é aprovado por resultado de desenvolvimento.** O desenvolvimento (blocos O1 a O3, jogos de liga) só **descarta** ou **deixa passar** candidatos. Quem passa vai ao novo lacrado.
- **Nada de confirmação aqui:** os 8 testes confirmatórios da H79 deixam de ser a regra de aprovação no desenvolvimento. A confirmação será feita no **novo lacrado**, com a família reduzida aos **finalistas (1 ou 2 mercados)**, n recalculado pelo desvio medido na triagem e **novo pré-registro com hash, escrito antes de abrir qualquer dado novo**.
- Candidatos: C-LR e C-GB (a rede neural continua só como termômetro e nunca passa). Mercados: 1X2, placar exato, Over 2,5, Ambos Marcam. Cada par (candidato, mercado) é avaliado contra a **referência fixa do mercado** (1X2 → Elo; placar → v1; Over 2,5 → v1; Ambos Marcam → Poisson-liga). Mesmo walk-forward, atraso de 1 dia, blocos e métricas do plano.

## 2. Critérios de DESCARTE (objetivos, fixados agora)
Diferença = perda do candidato menos perda da referência (negativa = candidato melhor). IC95% por bootstrap em pares sobre os jogos de liga (2.000 reamostras, semente fixa 20261126), **sem correção de multiplicidade** (é triagem). Um par (candidato, mercado) é **descartado** se ocorrer qualquer um:
- **D1 (piora provada):** em **pelo menos 2 dos 3 blocos** (O1, O2, O3), o IC95% da diferença do bloco fica **inteiro acima de zero**.
- **D2 (sem ganho que valha um lacrado):** a estimativa **agregada** (O1+O2+O3) da diferença é **maior que −0,5 × o ganho mínimo de interesse do plano**, isto é, maior que **−0,005** (1X2), **−0,010** (placar) ou **−0,0015** (Over 2,5 e Ambos Marcam), **e** o sinal é favorável ao candidato em menos de 2 dos 3 blocos.
- **D3 (calibração):** o erro de calibração (ECE, 10 faixas de mesmo tamanho; no 1X2 as três classes juntas) do candidato é **pior que o da referência em mais de 0,01** no agregado; no placar exato, a razão entre os gols totais esperados e os observados fica **fora de 0,95 a 1,05**.
- **D4 (integridade):** qualquer falha na auditoria de vazamento, ou treino que veja um jogo com data posterior ao corte − 1 dia, **invalida a rodada** (não é descarte do candidato: a rodada é refeita).

## 3. Quem sobrevive e como vira finalista
- **Sobrevivente:** par que não foi descartado por D1, D2 nem D3.
- **Finalistas:** no máximo **2 mercados**. Ordem pela **estimativa agregada padronizada** (média da diferença ÷ erro-padrão), do mais favorável ao menos; vale o melhor candidato de cada mercado; empate decide-se por menor risco de sobreajuste (C-LR antes de C-GB). Mercados em que nenhum candidato sobrevive saem.
- **Novo lacrado:** família = número de finalistas (1 ou 2 testes; Holm com nível 0,05 ou 0,025); n pelo **desvio medido** da triagem; critérios de aceitar, rejeitar e inconclusivo escritos com hash **antes** de abrir qualquer dado novo.
- **Aviso de viés:** a estimativa usada para ordenar os finalistas é otimista (foi escolhida entre vários pares). Por isso ela nunca aprova nada; só o lacrado aprova.

## 4. Lembrete honesto sobre o poder
O desvio usado nos tamanhos da H86 é um **proxy conservador**: a diferença de perda entre dois modelos de famílias diferentes. Um candidato de ML recebe Elo, v1 e Poisson-liga como entradas e tende a diferir **menos** da referência, então o desvio real candidato × referência tende a ser **menor**, e o **poder real, maior** que o calculado (44% a 77% em liga). Isso não será presumido: o desvio será **medido** na triagem e é ele que dimensiona o lacrado.

## 5. O que fica proibido depois de ver os resultados
Trocar referências, métricas, blocos, grade, semente ou os limiares D1 a D3; reaproveitar o lacrado ou o selo anteriores; mudar a lista de finalistas por critério que não seja o da seção 3.
