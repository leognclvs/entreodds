# Plano: o machine learning melhora a previsão? (H76, revisado em H78 a H83) — PRÉ-REGISTRO v2

Preparado em 26/11/2026; **revisado em 26/11/2026 com as decisões do usuário (H78 a H83)**: ambiente autorizado, família confirmatória de **8 testes**, odds fora do estudo, passo 0 executado. **Somente experimentos**: produção, v0, lacrado e selo ficam intocados, e este estudo não instala nada nem altera `requirements.txt`. Tudo abaixo está **escrito antes de qualquer rodada**; os números de tamanho amostral usam desvios **estimados** e serão recalculados com os dados reais no passo 1, antes de rodar os candidatos.

## 0. Biblioteca e ambiente (AUTORIZADO em 26/11/2026; criado no passo 0)
- **Biblioteca:** `scikit-learn` (regressão logística, gradient boosting por histograma, rede pequena), mais `numpy`, `scipy` e `pandas` (o pandas e o numpy já são usados nos experimentos). **LightGBM não é necessário**: o `HistGradientBoosting` do scikit-learn faz o mesmo papel e evita uma biblioteca a mais.
- **Ambiente criado (H78):** `C:\Users\leona\ambientes\ml_experimentos\` (Python 3.14.0, que **tem wheels** das quatro bibliotecas, então não foi preciso 3.12 ou 3.13); versões: scikit-learn 1.9.1, numpy 2.5.5, scipy 1.18.1, pandas 3.1.1 (lista completa em `versoes.txt` na mesma pasta). Instalado só com `--only-binary`. **Sem pyarrow:** os arquivos `.parquet` dos experimentos não são lidos neste ambiente; o estudo parte dos CSV (`partidas.csv`, `xg_status.csv`) e, se algum parquet for necessário, pede-se autorização antes.
- **Isolamento (plano original):** um ambiente virtual **fora do repositório** (por exemplo `C:\Users\leona\ambientes\ml_experimentos\`), com versões fixadas; **o `venv` e o `requirements.txt` do projeto não são tocados**, e nada disso vai para o deploy. Atenção: o Python local é 3.14; se não houver wheels do scikit-learn para ele, o ambiente usa um Python 3.12 ou 3.13 (a confirmar no passo 0).
- **Produção (se algum candidato passar):** o treino fica **offline**; o modelo é exportado para um arquivo (pesos da regressão, tabelas das árvores ou matrizes da rede) e a previsão é feita **sem scikit-learn** (Python puro ou numpy). Assim o deploy não ganha uma biblioteca grande.

## 1. Candidatos (3 no total, pré-registrados) e mercados-alvo
Em termos simples: cada candidato aprende, a partir do passado, quais sinais (força dos times, forma, descanso, estatísticas) combinam com o resultado dos jogos seguintes.

| # | Candidato | Mercado alvo | Por que poderia ajudar | Risco de overfitting |
|---|---|---|---|---|
| C-LR | **Regressão logística regularizada** (L2) | 1X2 (3 classes); exploratório: Over 2,5 e Ambos Marcam (sim/não) | combina Elo, forma, descanso e médias de gols de forma linear e estável; é o "ML mais simples" e o melhor ponto de partida | **baixo** (poucos parâmetros, regularização forte) |
| C-GB | **Gradient boosting** (árvores rasas, `HistGradientBoosting`) | **placar exato** (via dois modelos de contagem de gols, casa e fora, que geram a matriz de placares) e 1X2; exploratório: totais e Ambos Marcam (saem da mesma matriz) | pode capturar interações (por exemplo, descanso curto × time fraco × fora de casa) que Elo e v1 não veem | **alto** (muitas combinações possíveis; controlado com árvores rasas, mínimo de 100 jogos por folha, parada antecipada no passado recente) |
| C-NN | **Rede neural pequena** (1 camada de 16 unidades), **só comparação** | 1X2 | verifica se não-linearidades suaves ajudam | **muito alto** com ~8 mil jogos; **não pode ser aprovada**, só serve de termômetro |

Sem busca aberta de modelos: os três acima, com **uma grade minúscula** (regressão: `C` em {0,01; 0,1; 1}; boosting: profundidade em {2, 3}; rede: `alpha` em {0,001; 0,01}), escolhida **de forma online só com o passado** (como a escolha de hiperparâmetros da v1).

## 2. Variáveis (o que existe hoje no banco e o que falta)
**Existem (todas calculáveis só com o passado de cada jogo):**
- **Força:** Elo compartilhado entre competições (código dos experimentos), ratings da v1 (ataque, defesa, mando), λ do Poisson-liga e do v0, nível de gols da competição.
- **Forma recente:** pontos e gols (marcados e sofridos) nos últimos 3, 5 e 10 jogos, em casa e fora.
- **Mando e calendário:** mando, tipo de competição (liga, misto, copa), **descanso** (dias desde o último jogo, em qualquer competição), jogos já disputados, fase da temporada.
- **ACHADO DO PASSO 0 (regra "ausente nunca vira zero"):** em `partidas.csv` o extrator gravou estatística ausente como **0**: **2.626 dos 8.367 jogos (31,4%) não têm xG** (`xg_status.csv`), e nesses jogos 58% têm chutes dos dois lados iguais a zero (contra 1,2% nos demais). Regra aplicada nas variáveis: xG ausente = vazio; chutes, chutes no alvo, escanteios, faltas, passes e posse com os dois lados em 0 = vazio; a média móvel só existe com pelo menos 2 jogos com dado entre os últimos 5. Cobertura resultante por jogo (lado da casa): xG 68,6%, chutes 80,8%, posse 87,1%.
- **Estatísticas coletadas:** médias móveis de xG, chutes, chutes no alvo, posse, escanteios, faltas, cartões e passes **dos jogos anteriores** (cobertura: **xG em 6.501 e chutes em 7.621 das 9.393 partidas encerradas**; posse em 8.191); as estatísticas **do próprio jogo nunca entram**.
- **Jogadores e eventos:** 325.777 linhas de estatística de jogador e 147.936 eventos (só dos jogos passados; usos possíveis: concentração de gols, profundidade do elenco).
- **Árbitro:** nome em 7.067 das 9.393 encerradas.
**Faltam (não existem hoje):** lesões e suspensões, **escalações prováveis antes do jogo** (as 8.143 escalações em cache foram coletadas depois), clima e viagem, importância do jogo (título, rebaixamento: só derivável da tabela), mercado de apostas.

**LIMITAÇÃO REGISTRADA (H80): odds fora do estudo por ora.** O usuário buscará fontes com licença clara; **nada será baixado do football-data.co.uk**. Quando houver fonte, preparar a estrutura (tabela, mapeamento de times, época das odds) é um passo separado, com autorização. Este estudo não usa a odd como variável nem como benchmark.

**Odds históricas: NÃO temos.** Contagem real no banco: `Match.odds_home`, `odds_draw` e `odds_away` = **0 partidas**; `MatchMarketOdds`, `BolaoMatchOdds`, `BettingOpportunity` e `PredictionLog` = **0 linhas**; nenhuma chave de odds no cache da coleta. O único contato com odds foi o CSV da Premier League 26/27 do football-data.co.uk (89 partidas), cujas colunas de odds são **ignoradas** na importação e não foram guardadas. **Fonte possível, não usada:** o football-data.co.uk publica odds de fechamento de várias ligas europeias e do Brasileirão, mas (H60) o site **não publica licença de reuso**, exigiria baixar dados novos e mapear nomes de times para os nossos ids. Sem odds, **a odd do mercado fica fora como variável e como benchmark** neste estudo; incluí-la é um passo opcional que precisa da sua autorização e de uma decisão sobre a licença.

## 3. Validação (sem vazamento)
- **Walk-forward:** cada previsão usa um modelo treinado **só com jogos encerrados antes do início do jogo, com 1 dia de atraso** (regra `ATRASO` da Elo e da recalibração; **achado do passo 0:** a v1 usa atraso de **3 horas** em `protocolo_v1.py`, então a v1 de referência no placar enxerga resultados um pouco mais recentes que os candidatos de ML, o que é **conservador contra o ML**; fica registrado, e a paridade do passo 2 usa o atraso de cada código); as variáveis de cada jogo também só olham o passado. Re-treino por bloco (e a cada 30 dias dentro do bloco).
- **Blocos externos:** os mesmos O1, O2 e O3 da v1 (O1 = 2025-08-01..2026-02-01, O2 = 2026-02-01..2026-07-01, O3 = 2026-07-01..2026-10-05); hiperparâmetros escolhidos na janela imediatamente anterior a cada bloco, nunca nele.
- **Auditoria de vazamento antes de rodar:** (i) tabela de variáveis com a data de cada coluna; (ii) teste que embaralha os resultados futuros e confere que o modelo não os vê; (iii) teste de paridade das variáveis (Elo, v1, Poisson-liga) com os experimentos já publicados.
- **Métricas:** as mesmas dos experimentos anteriores: log loss (e RPS no 1X2; Brier nos binários), com **IC95% por bootstrap em pares** das diferenças por jogo.
- **Comparações:** v0, Poisson-liga, **v1 (C1)** e **Elo** (para o 1X2). A odd do mercado: **não há** (seção 2).
- **Referência fixa por mercado (definida agora):** 1X2 → **Elo**; Over 2,5 → v1; Ambos Marcam → Poisson-liga; placar exato → **v1**. As comparações com v0 e demais são descritivas.
- **Novo lacrado só para o que passar no desenvolvimento** (seção 6). O lacrado e o selo existentes não são reabertos.

## 4. Controle de falso positivo (REVISADO em H79: 8 testes confirmatórios; escrito antes de rodar)
- **Candidatos:** 3 (2 aprováveis, a rede só comparação). **Configurações da grade:** 7, escolhidas só com o passado.
- **Testes confirmatórios (a família que pode aprovar): 8** (decisão do usuário) = {C-LR, C-GB} × {1X2, placar exato, Over 2,5, Ambos Marcam}, cada um contra a referência fixa do mercado. **Correção de Holm** sobre os 8: limiares ordenados 0,05/8 = **0,00625** (menor p), 0,00714, 0,00833, 0,01, 0,0125, 0,01667, 0,025 e 0,05 (maior p). O IC usado no critério (a) tem o nível do menor limiar, **99,375%** (z bilateral = 2,734), o mais exigente, que controla o erro da família em 0,05. (A versão anterior, com 4 testes, usava 0,0125 e 98,75%.)
- **Exploratórios (não aprovam nada sozinhos):** a rede em tudo e as comparações com o v0. Relatados com IC95% sem correção, rotulados "exploratório".
- **Tamanho amostral mínimo, RECALCULADO para 8 testes (H79; estimativa, a refazer no passo 1 com o desvio real):** com nível 0,00625 (z = 2,734) e poder de 80% (z = 0,8416), **n = ((2,734 + 0,8416) × desvio / ganho mínimo)²**:
  - **1X2:** desvio ≈ 0,10 (suposição), ganho −0,010 → **n ≈ 1.280 jogos de liga** (antes, com 4 testes: ≈ 1.115);
  - **placar exato:** desvio ≈ 0,23 (medido no lacrado anterior), ganho −0,020 → **n ≈ 1.690** (antes ≈ 1.475);
  - **Over 2,5 e Ambos Marcam:** desvio ≈ 0,05 (Brier, suposição), ganho −0,003 → **n ≈ 3.550** (antes ≈ 3.100).
  - **Jogos avaliáveis (passo 0, só com os dois ids de time, blocos O1+O2+O3): 2.724 de liga**, 4.853 no total (liga: O1 581, O2 801, O3 1.342). Poder aproximado com 2.724 jogos de liga: 1X2 ≈ 99%, placar ≈ 96%, **Over 2,5 e Ambos Marcam ≈ 65%** (≈ 56% se o conjunto avaliável for de ≈ 2.300 jogos de liga, como no pool da v1). **Consequência declarada:** os dois mercados binários podem ficar "inconclusivos" por falta de poder, mesmo se houver ganho real; isso não é evidência contra o modelo. Por decisão do usuário, ficam na família confirmatória.
  - (Cálculo antigo, para registro, com nível 0,0125 e z = 2,50:) **1X2**, desvio por jogo da diferença de log loss ≈ 0,10 (suposição) e ganho mínimo de interesse −0,010 → n ≈ ((2,50 + 0,84) × 0,10 / 0,010)² ≈ **1.120 jogos de liga**; **placar exato**, desvio ≈ 0,23 (medido no lacrado anterior) e ganho mínimo −0,020 → n ≈ ((2,50 + 0,84) × 0,23 / 0,020)² ≈ **1.480 jogos de liga**. Para Over 2,5 e Ambos Marcam, com desvio ≈ 0,05 em Brier e ganho mínimo −0,003, seriam ≈ **3.100 jogos**: **não há poder no desenvolvimento**, por isso são exploratórios. O desenvolvimento tem ≈ 4.850 jogos avaliáveis (≈ 2.300 de liga no pool da v1), o que cobre 1X2 e placar.
- **Critério de ACEITAR (no desenvolvimento), por teste confirmatório:** (a) IC ajustado (Holm, 99,375%) da diferença contra a referência **inteiro abaixo de zero** (vale também o veredito do Holm sequencial); (b) estimativa de pelo menos **−0,010 no 1X2** (log loss), **−0,020 no placar** ou **−0,003 em Over 2,5 e Ambos Marcam** (Brier); (c) mesmo sinal em **2 dos 3 blocos**; (d) calibração (ECE) não pior que a da referência por mais de 0,01; (e) nenhum tipo (liga, misto, copa) com piora provada; (f) auditoria de vazamento aprovada.
- **Critério de REJEITAR:** IC ajustado da diferença **inteiro acima de zero**, ou estimativa pior que zero nos 3 blocos. **Entre os dois: inconclusivo = nada muda.**
- **Proibido depois de ver os resultados:** trocar métricas, referências, grade, blocos ou critérios; olhar o lacrado.

## 5. Custo, tempo e mudança no site (se algum passar)
- **Treino (offline):** regressão logística: menos de 1 s; boosting: de 1 a 10 s em ~8 mil jogos e ~40 variáveis; rede: alguns segundos; busca da grade: minutos. Rodaria no computador ou numa tarefa agendada, **nunca durante um pedido do site**.
- **Previsão por jogo, em produção:** menos de 1 ms (regressão), de 1 a 5 ms (árvores), da ordem de 1 ms (rede), mais o cálculo das variáveis do jogo (consultas ao banco já em cache, como o cache rápido da previsão).
- **O que mudaria no site:** só o mercado aprovado, trocado atrás de uma chave reversível (como o C4 e a v1), com selo "modelo estatístico", aviso de qualidade medida e o v0 como reserva. **Se nenhum candidato passar, o site não muda.** O deploy não ganha biblioteca (inferência sem scikit-learn).

## 6. Passos em ordem (PARE entre eles)
0. **Autorizações do usuário (DADAS em 26/11/2026) e EXECUÇÃO do passo 0:** ambiente isolado criado, família de 8 testes, odds fora do estudo; **preparação e auditoria de vazamento executadas** (`backend-eo/experimentos/ml/auditoria_passo0.py`, resultado em `ml/saida_passo0.json`; nenhum modelo treinado). **PARE** (feito; relatório ao usuário).
1. **Tabela de variáveis e auditoria de vazamento** (sem modelos), recálculo dos desvios e do tamanho amostral com os dados reais, e relatório de cobertura. **PARE** com os números.
2. **Replicar os números já publicados** (v0, Poisson-liga, v1, Elo) no ambiente novo, como teste de paridade. **PARE.**
3. **Pré-registro assinado:** este plano atualizado com os números do passo 1, hash do documento, do código e da lista de jogos. **PARE** para o seu ok.
4. **Rodar uma única vez** os 3 candidatos no desenvolvimento, sem ajustar nada depois.
5. **Veredito** pelos critérios da seção 4. **PARE.**
6. **Só para o que passar:** desenho de um **novo lacrado** (corte, ≈ 1.100 a 1.500 jogos de liga conforme o mercado, critérios fixados antes), com previsões registradas antes dos jogos, e novo passo de decisão. O que não passar **não vai para o lacrado e não muda o site**.
