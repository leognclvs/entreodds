# Pré-registro assinado da TRIAGEM de ML no desenvolvimento (passo 3, H99)

Escrito em 26/11/2026, **antes de qualquer candidato ser treinado com dado real**. A triagem **não foi executada**; ela só roda depois que o usuário ler este documento e autorizar. Não altera o plano (hash da H83) nem o adendo (hash da H91): apenas fixa os detalhes de execução que faltavam. O que está aqui não pode mudar depois de ver resultado (seção 10).

## 1. Hashes (SHA-256) — o código recusa rodar se algum não conferir
Linhas no formato `HASH_NOME: valor` são lidas pelo próprio código (`passo3_triagem.py --executar`), que recalcula cada hash e para se qualquer um diferir.

```
HASH_CODIGO: c4ee92c7df870914ed07009f56bc7b60f522e5e29f3a54b14455bccdcd2d70fb
HASH_TABELA: 9c345d95ec35be7c63a2e1870b79f27338cafc723b546bdf220602e6a3ae8255
HASH_LISTAS: 4d4249c9d6f36c2f8fa75d149b79ad563b7cd7d29606342e072876e722fec0bd
HASH_PARAMETROS: 804d2c65205d87e2047c45dff18bc61ebf2412ac4f9e333091177a67c96c5640
HASH_ADENDO: 5563814b1882e41b2c2c4fc7a92f8f6d19b9211328899a4200ed5e7e24a69e75
```
- **CODIGO** = `backend-eo/experimentos/ml/passo3_triagem.py` (treino, avaliação, critérios D1 a D4, auditoria de integridade e sensibilidade; um único arquivo).
- **TABELA** = `ml/dados_ml/variaveis_finais.csv` (6.908 jogos de desenvolvimento, passo 2, mesmo hash da H95; não versionada).
- **LISTAS** = `ml/triagem_listas.csv` (jogo, data, tipo, bloco, papel; gerada por `--listas`, que não treina). Hashes dos ids ordenados (um por linha) por bloco: treino antes de O1 (2.055 jogos, 1.992 de liga) `1ad164a00f1d214711b8b259dd236dcb4c7c26a6350457eabc36a28a89fd92ae`; O1 (768; liga 581) `836e7eefcf32f9961cdfc9950542f17681391035bbce5d8adc24660226f45538`; O2 (1.961; liga 801) `da33662431fabe16aaaa924dd132a98b1478744e731bb179becab78d5e3fcf39`; O3 (2.124; liga 1.342) `bb91b4cc164babcc652b576314a0c49b91b83d3e2c930955417729348603d675`.
- **PARAMETROS** = hash do conjunto de constantes do código (grade de hiperparâmetros, parâmetros do boosting e da rede, blocos, 30 dias de re-treino, janela de 180 dias, 2.000 reamostras, semente, ganhos mínimos, limiares D3, mínimo de treino).
- **ADENDO** = `docs/ADENDO_TRIAGEM_ML.md` (critérios D1 a D4 e regra de finalistas, H91). O plano continua em `92d6527c2f8efc6ebc0cb5943ae08aed5ad49795e58d6fa34a7663ba983c6213`.
- Ambiente: `C:\Users\leona\ambientes\ml_experimentos\` (Python 3.14.0, scikit-learn 1.9.1, numpy 2.5.5, scipy 1.18.1, pandas 3.1.1). Semente única: **20261126**.

## 2. Dados e listas de jogos
- Só **desenvolvimento** (jogos com data < 05/10/2026). O lacrado anterior e o selo não são lidos; `partidas.csv` não é alterado. Nenhum dado novo é coletado.
- **Papéis:** jogos *antes de 01/08/2025* (2.055) só entram como treino; os jogos dos blocos **O1 = [2025-08-01, 2026-02-01)**, **O2 = [2026-02-01, 2026-07-01)** e **O3 = [2026-07-01, 2026-10-05)** (4.853 jogos) são avaliados, cada um só pelo modelo treinado antes dele, e depois entram no treino dos blocos seguintes.
- **Decisão (D1 a D3) só com jogos de LIGA** dos três blocos (2.724 jogos: O1 581, O2 801, O3 1.342). Misto e copa entram no treino (variável `tipo`) e são relatados à parte, sem decidir.
- **56 jogos sem λ da v1** (todos de 28/07 a 20/08/2023, a v1 ainda sem 50 jogos de treino): **excluídos do treino** de todos os candidatos (regra: linha com qualquer das entradas Elo, Poisson-liga ou v1 ausente não entra no treino). Nenhum está entre os 4.853 avaliados (cobertura da v1 no pool: 100%).

## 3. Candidatos, variáveis e tratamento de ausentes
- **C-LR:** regressão logística L2 para o 1X2 (3 classes), Over 2,5 e Ambos Marcam (binários, um modelo cada); para o **placar exato**, **duas regressões de Poisson L2** (gols da casa e do fora) com a mesma força de regularização (`alpha = 1/(C·n_treino)`). *Esclarecimento sobre o plano:* o plano lista a regressão linear só no 1X2 e nos binários; a quarta entrada da família de 8 testes ({C-LR, C-GB} × 4 mercados) exige um placar para o C-LR, e a regressão de Poisson é o equivalente linear regularizado.
- **C-GB:** `HistGradientBoosting`: classificador para o 1X2; dois regressores de Poisson (gols da casa e do fora) para o placar, de onde saem também **Over 2,5 e Ambos Marcam** (da mesma matriz, como no plano). Taxa 0,05; até 300 árvores; mínimo de 100 jogos por folha; L2 = 1,0; **parada antecipada no passado recente**: ajusta nos 85% mais antigos do treino, escolhe o nº de árvores (mínimo 20) pela perda nos 15% mais recentes e refaz com todo o treino.
- **C-NN:** rede de 1 camada de 16 unidades, **só no 1X2 e só como termômetro** (descritivo; não sobrevive, não é finalista).
- **Variáveis (todas do passo 2, só passado com 1 dia de atraso):** log das 3 probabilidades da Elo; log do λ da casa e do fora do Poisson-liga e da v1 (1 dia); forma (pontos, gols pró e contra) dos últimos 5 jogos, geral e por mando; descanso (log1p, teto de 30 dias); jogos anteriores (log1p); xG e chutes médios dos últimos 5 jogos; tipo da competição. Para casa e fora separados. Nenhuma estatística do próprio jogo.
- **Ausentes (xG, chutes, forma, descanso):** *boosting* usa o tratamento nativo de ausentes; *regressão e rede* trocam pelo valor médio **do treino** e recebem uma coluna indicadora de ausência por variável (ajustada só no treino), com padronização ajustada só no treino. Ausente nunca vira zero (H82).

## 4. Walk-forward e hiperparâmetros
- **Re-treino a cada 30 dias dentro de cada bloco.** Para prever os jogos de [t, t + 30 d) o treino usa só jogos com **data < t − 1 dia** (o código confere por `assert` em cada re-treino; D4).
- **Grade (a mesma do plano):** C da regressão em {0,01; 0,1; 1}; profundidade do boosting em {2; 3}; alpha da rede em {0,001; 0,01}. **Escolhida uma vez por bloco, só no passado:** treina com jogos de data < início do bloco − 180 d − 1 d e mede na janela [início − 180 d, início − 1 d) (todos os tipos, mesma perda do mercado: log loss no 1X2 e nos binários da regressão; log loss do placar para o Poisson e para o boosting do placar). O mesmo C vale para os dois gols; o Over 2,5 e o Ambos Marcam do boosting usam a profundidade escolhida para o placar.

## 5. Referências e métricas
- **Referência fixa por mercado:** 1X2 → **Elo**; placar → **v1**; Over 2,5 → **v1**; Ambos Marcam → **Poisson-liga**. A v1 e o Poisson-liga são as versões do passo 2 (**atraso de 1 dia**, a mesma regra dos candidatos), não a v1 publicada de 3 h; a paridade da v1 de 3 h com o publicado já foi provada (diferença 0,0). Conferência de sanidade das referências com dados reais (`--paridade-referencias`, nenhum candidato): v1 − Elo no 1X2 **−0,0088** (passo 1: −0,0088); placar v1 − Poisson-liga **−0,0487** (passo 1, com a v1 de 3 h: −0,0511); Over 2,5 **−0,0010** (−0,0024); Ambos Marcam **+0,0008** (+0,0001). Direções iguais; as diferenças de até ≈ 0,003 vêm do atraso de 1 dia.
- **Perdas:** 1X2 log loss (e RPS, só descritivo); placar exato = −log da probabilidade do placar numa matriz de Poisson independente 0 a 10 gols, **sem normalizar** (mesma convenção do passo 1); Over 2,5 e Ambos Marcam Brier. Diferença = candidato − referência (negativa = candidato melhor).
- **IC95%:** bootstrap em pares sobre os jogos de liga, 2.000 reamostras, semente 20261126, por bloco e no agregado, **sem correção de multiplicidade** (é triagem).
- **Calibração:** ECE com 10 faixas de mesmo tamanho (1X2: as três classes juntas); no placar, razão entre gols esperados e observados.

## 6. Critérios de descarte (adendo H91, sem mudança) e como o código os aplica
- **D1:** em ≥ 2 dos 3 blocos o IC95% da diferença fica inteiro acima de zero. **D2:** diferença agregada > −0,5 × ganho mínimo (−0,005 no 1X2, −0,010 no placar, −0,0015 em Over 2,5 e Ambos Marcam) **e** sinal favorável em < 2 dos 3 blocos. **D3:** ECE do candidato pior que o da referência em mais de 0,01; no placar, razão de gols fora de 0,95 a 1,05. Descartado se qualquer um ocorrer.
- **D4 (integridade desta execução), feita pelo código antes de avaliar:** usando **a mesma função de treino**, no 1º período do bloco O2, com hiperparâmetros fixos, C-LR e C-GB: (1) embaralhar os resultados de todos os jogos com data ≥ corte − 1 dia **não pode mudar nenhuma previsão** (diferença < 1e-12); (2) controle positivo: embaralhar o treino **tem** de mudar (> 1e-4); (3) controle negativo: deixar entrar 7 dias do futuro **tem** de mudar (> 1e-6). Falha em qualquer um (ou qualquer `assert` de data) **invalida a rodada**: `D4_valida = false`, nada é decidido e a rodada é refeita.
- **Finalistas:** no máximo 2 mercados; vale o melhor sobrevivente de cada mercado pela estimativa agregada padronizada (−média ÷ erro-padrão); empate: C-LR antes de C-GB; mercado sem sobrevivente sai. **Viés otimista declarado; nada é aprovado** (só o novo lacrado aprova). O desvio **medido** da diferença (candidato − referência) em cada finalista fica registrado e dimensiona o lacrado (n mínimo com Holm de 1 ou 2 testes, poder 80%, ganhos mínimos do plano). O código também imprime o n mínimo de todos os pares, para comparar com o proxy do passo 1 (lembrete do adendo: o desvio do proxy é conservador, o poder real pode ser maior).

## 7. Sensibilidade pré-registrada: só linhas `hp_so_passado` (regra da H95)
- **Por quê:** os 2.055 jogos anteriores a 01/08/2025 têm λ da v1 calculado com hiperparâmetros escolhidos **com olhar adiante** (os do bloco O1). Todos os 4.853 jogos dos blocos têm `hp_so_passado`.
- **Como:** repete a triagem treinando **só com linhas `hp_so_passado`** (os jogos de O1 e depois O2), com os **mesmos hiperparâmetros** escolhidos na rodada principal (não escolhe de novo). Só dá para avaliar **O2** (treino: O1) e **O3** (treino: O1 e O2); o bloco O1 não tem treino limpo anterior (mínimo de 300 linhas de treino por período, senão o período não é avaliado). Sem a rede.
- **Regra de decisão da sensibilidade (mecânica):** para cada par (candidato, mercado) compara-se o descarte (D1 a D3 recalculados só com **O2 + O3**, onde D1 e D2 exigem a **maioria** dos blocos avaliados, isto é, 2 de 2) da rodada principal restrita a O2 + O3 com o da rodada limpa. **Se a decisão diferir, vale a versão limpa (S1)** para aquele par e ele é marcado "sensível ao olhar adiante".

## 8. Tratamento dos 56 jogos sem λ da v1
Excluídos do treino (seção 2); registrados na saída (`jogos_sem_v1_excluidos_do_treino = 56`). Não há ausência de v1 nos jogos avaliados (cobertura 100%), então nenhuma previsão deixa de existir; qualquer período avaliado com previsão ausente interrompe o código por `assert` (não imputa).

## 9. O que foi feito antes de assinar, e o que NÃO foi
- **Feito:** o código foi exercitado **inteiro sobre dados sintéticos sorteados** (`--sintetico`, sem ler nenhum dado real): rodou de ponta a ponta em 163 s, a auditoria D4 passou e seus controles positivo e negativo detectaram a mudança, e o relatório e a sensibilidade foram gerados sem valores ausentes. Os números dessa execução **não têm significado** e não foram usados. Com dados reais foram executados só `--listas` (gera as listas) e `--paridade-referencias` (perdas das três referências, sem candidato).
- **Não feito:** **nenhum candidato foi treinado com dado real; nenhum resultado dos candidatos existe.** O lacrado e o selo não foram tocados.
- **Limitações declaradas:** (a) Elo vem do resultado publicado (não recalculada; atraso de 1 dia); (b) sem odds (H80); (c) v0 e as comparações descritivas com ele ficam fora desta rodada (a tabela do passo 2 não traz o v0); (d) a regressão de Poisson no placar do C-LR é complemento ao plano (seção 3); (e) a v1 de referência usa 1 dia de atraso (a publicada, 3 h; paridade na seção 5); (f) com ≈ 2.724 jogos de liga o poder é de 44% a 77% no proxy (H86), por isso é triagem; (g) os binários do C-GB saem da matriz do placar, como no plano.

## 10. Proibido depois de ver os resultados
Trocar referências, métricas, blocos, grade, semente, limiares D1 a D3, o código (qualquer byte muda o hash e o código recusa rodar), a lista de jogos ou a regra de finalistas; reaproveitar o lacrado ou o selo anteriores; rodar a triagem mais de uma vez para o mesmo registro (a exceção é D4 inválido: a rodada é refeita **com o mesmo código**). Qualquer correção de código exige **novo pré-registro com novo hash**, escrito antes de rodar.

## 11. Como será executada (depois da autorização do usuário)
Dentro de `backend-eo/experimentos`: `ml_experimentos\Scripts\python.exe ml/passo3_triagem.py --executar` (≈ 3 a 6 minutos). Escreve `ml/saida_triagem.json` (resultados, hiperparâmetros por bloco, períodos, D4, finalistas, sensibilidade) e `ml/triagem_previsoes.csv` (não versionado). O relatório vai para `docs/ML_TRIAGEM_RESULTADO.md` e a H do resultado, e **PARA** para o seu ok antes do desenho do novo lacrado.
