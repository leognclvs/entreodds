# Plano: v1 no placar exato em produção e novo lacrado (H69) — SÓ PLANO, nada ativado

Preparado em 26/11/2026, **somente leitura**. O **v0 segue no site** e o **C4 continua desligado** (`PREDICTION_EXACT_SCORE_ENGINE=v0`). Nada deste plano mexe no lacrado existente (`experimentos/resultados/lacrado/`), no selo nem na coleta. Cada passo termina em **PARE**: o seguinte só começa com o ok do usuário.

## Decisões do usuário (26/11/2026) e pré-registro
- **numpy:** aceito para a v1 em produção; **será decidido de novo no passo de integração**. **Nada foi instalado** e `requirements.txt` está intacto. No **passo 2** mede-se também a versão em **Python puro**, só para comparação, e confirma-se se o numpy roda no deploy (Railway) sem estourar tamanho nem tempo de build. Já medido hoje, só para dimensionar: ajuste da v1 com numpy sobre os dados dos experimentos (7.981 jogos, 2.389 parâmetros) levou **≈ 0,05 s por ajuste** (a estimativa da seção 2 era 0,1 a 0,5 s); o wheel do numpy para Linux (cp312, manylinux) tem **15,7 MB** (instalado, ≈ 35 MB mais ≈ 21 MB de bibliotecas no Windows). **Não consegui confirmar o Railway** (sem acesso): fica para o passo 2.
- **Novo lacrado: ACEITO** com **1.100 jogos de liga (≈ 10 semanas)** e os **critérios de aceitação, rejeição e inconclusivo da seção 4, exatamente como escritos**. Este texto é o **pré-registro**: o SHA-256 deste arquivo no momento da aceitação está na H73 de `DECISOES.md`; qualquer mudança nos critérios depois disso exige novo registro datado. **Nenhum lacrado foi criado ou aberto**, e o lacrado e o selo anteriores não foram tocados.

## 0. Ponto de partida (evidência, ver H61)
No placar exato, a v1 (C1) foi melhor que o Poisson-liga no lacrado em ligas (Δ log loss −0,0443 [−0,0604; −0,0284], n = 787) e mistos (−0,1008 [−0,1737; −0,0351], n = 141), e sem evidência em copas (+0,0608 [−0,0287; +0,1416], n = 145). **A v1 contra o v0 atual não foi medida no lacrado** (o v0 não estava nele) nem em par direto no desenvolvimento. Por isso o novo lacrado compara a v1 **com o v0 que está no site** e com o Poisson-liga (C4).

## 1. O que a v1 exige em produção
**Código (hoje só em `experimentos/`):**
- `v1_modelo.py` (364 linhas): ajuste por máxima verossimilhança penalizada (Poisson, ataque e defesa por time compartilhados entre competições, nível de gols e mando por competição, shrinkage, decaimento temporal, xG como informação extra), com um **otimizador L-BFGS próprio (sem scipy)**, e `distribuicao_placar` (matriz de placares).
- `v0c.py`/`construir_dados` (montagem dos dados) e `protocolo_v1.py` (escolha dos hiperparâmetros por validação temporal; **fica offline**, não vai para produção).
- **Dependência:** o código usa `numpy` (e `pandas` só nos experimentos). **`numpy` não está em `requirements.txt`** (o híbrido C4 foi escrito em Python puro justamente por isso). Duas saídas, **decisão do usuário**: (a) aceitar `numpy` como dependência nova; (b) portar a v1 para Python puro (sem vetorização; ver custo abaixo). Recomendação: (b) se o tempo medido for aceitável, para manter a regra "sem dependência nova" e a paridade testável; (a) caso contrário.

**Dados de treino (todos já no banco, nada novo a coletar):** partidas `finished` de todas as competições (placar, data, competição, times por id, xG quando existe, tipo da competição: liga, misto ou copa). **Nenhum arquivo local** (`experimentos/dados/` fica de fora). Os **hiperparâmetros** são fixos num arquivo versionado (`v1_hp.json`), escolhidos offline antes do lacrado e **nunca reescolhidos depois de ver o lacrado**.

**Integração (mesmo desenho do C4):** só o mercado `exact-score` da aba "Previsões", atrás de uma chave reversível (`PREDICTION_EXACT_SCORE_ENGINE = v0 | hibrido | v1`), sem escrita no banco, sem migração; Bolão e jogo ao vivo continuam no v0. O mercado trocado leva o campo `model`.

## 2. Custo e tempo de cálculo por jogo
- **Ajuste (uma vez por dia, ou quando termina um jogo):** L-BFGS de até ~60 iterações sobre ~8 mil partidas e ~700 times; cada iteração percorre as partidas uma vez. **Estimativa:** com numpy, da ordem de 0,1 a 0,5 s; em Python puro, da ordem de 2 a 8 s (**estimativas, não medições**; a medição é o passo 2). Resultado em cache por processo (como o cache rápido da previsão: chave com nº e data do último jogo encerrado), 5 a 10 minutos de validade.
- **Por jogo, depois do ajuste:** calcular λ casa e fora (soma de parâmetros) e a matriz 11 × 11: **menos de 1 ms**. A tela não espera o ajuste: ele roda no worker (ou na primeira chamada do dia).
- **Memória:** vetor de ~1.500 parâmetros (times e competições): desprezível.

## 3. Como evitar vazamento de dados
1. **Walk-forward estrito:** para prever um jogo, o ajuste usa só partidas **encerradas antes do início** dele e **com 1 dia de atraso** (regra `ATRASO` do backtest: um jogo só vale como "conhecido" 1 dia depois). Nenhuma estatística do próprio jogo (xG, placar) entra.
2. **xG ausente nunca vira zero** (regra já da v1); jogos sem xG usam só os gols.
3. **Hiperparâmetros fixados antes:** escolhidos em validação temporal aninhada só com dados anteriores ao corte do novo lacrado; congelados em `v1_hp.json` com hash registrado.
4. **Código e dados congelados:** hash do commit da v1, do `v1_hp.json` e da lista de ids do lacrado **antes** do primeiro jogo do lacrado, como no `selo_lacrado.py` (o selo atual não é tocado: cria-se um selo novo).
5. **Previsão registrada antes do jogo:** cada previsão de lacrado é gravada (arquivo de lacrado fora do banco, ou `PredictionLog` por decisão do usuário) **antes do apito**, com o instante; jogos previstos depois do início são descartados.
6. **Teste de paridade:** o código de produção reproduz o `v1_modelo.py` offline com diferença máxima de 1e-9 nos λ, na mesma base de dados.
7. **Ninguém olha o resultado do lacrado durante o período**; a abertura é única, com script pronto e ensaiado (como no lacrado anterior).

## 4. Desenho do novo lacrado (números calculados ANTES, a partir do lacrado anterior)
- **Corte:** jogos com **início a partir de uma data D0 declarada** (proposta: a segunda-feira seguinte à aprovação do passo 3) até que se complete o tamanho mínimo. Nada anterior a D0 entra.
- **Tamanho:** o desvio por jogo da diferença de log loss (v1 contra Poisson-liga) foi ≈ 0,23 (derivado do IC do lacrado anterior: meia-largura 0,0160 com n = 787 → erro-padrão 0,0082 → desvio 0,23). Para o **ganho mínimo que importa, Δ = −0,02**, com 95% de confiança e 80% de poder: **n ≈ ((1,96 + 0,84) × 0,23 / 0,02)² ≈ 1.040 jogos de liga**; se o ganho for o já observado (−0,0443), bastam ≈ 210. **Proposta: 1.100 jogos de liga** (a ritmo de ~110 por semana no pool atual, **cerca de 10 semanas**) e, para mistos e copas, só relato descritivo (poucos jogos). Estimativas derivadas, recalculadas no passo 3 com o desvio real do v0.
- **Comparações (todas por jogo, em pares):** (A) v1 contra **v0 do site**; (B) v1 contra **Poisson-liga (C4)**; (C) C4 contra v0 (para registrar o que o C4 vale). **Único desfecho primário:** log loss do placar exato nas ligas, comparação (A). (B) e (C) são secundárias. Controles de multiplicidade: um primário; secundárias sem nova decisão.
- **Critério de ACEITAÇÃO (fixado agora):** em ligas, (A) com IC95% **inteiro < 0** **e** estimativa ≤ −0,02 **e** (B) com IC95% inteiro < 0; e nenhum tipo (liga) com piora provada (IC95% inteiro > 0).
- **Critério de REJEIÇÃO:** (A) com IC95% inteiro > 0 (v1 pior que o v0), **ou** (B) com IC95% inteiro > 0.
- **Entre os dois:** INCONCLUSIVO = **nada muda** (v0 segue; decide-se estender o lacrado ou parar).
- **Mistos e copas:** só entram se, em cada tipo, o critério de aceitação valer com n ≥ 200 jogos; senão a v1 não é usada nesses tipos (continua o v0).
- **Falhas técnicas:** jogos sem previsão registrada antes do início, ou com xG/dados corrompidos, saem por regra declarada antes; a perda acima de 10% dos jogos invalida o lacrado.

## 5. Riscos
1. **Dependência (numpy)** ou lentidão do Python puro (passo 2 mede). 2. **Vazamento** por descuido (mitigado pelos itens 3.1 a 3.7). 3. **Incoerência entre mercados** na mesma tela: a v1 daria o placar, o v0 o 1X2 e os totais (a matriz do placar e o Over 2,5 podem divergir): exigir rótulo "modelo do placar" e checar a coerência antes de ligar. 4. **Dados em produção** diferentes dos do backtest (cobertura de xG, times sem id): paridade e relatório de cobertura. 5. **Tempo do lacrado** (≈ 10 semanas) e mudança de calendário (fim de temporada europeia) alterando o pool. 6. **Peso das ligas:** o ganho nas ligas europeias pode não valer para o Brasil: estratificar o relato. 7. **O que o v1 não cobre:** 1X2 (o Elo empata com a v1), totais (ganho pequeno): este plano é só placar.

## 6. Passos em ordem (PARE entre eles)
1. **Decisões do usuário:** numpy ou Python puro; arquivo de lacrado ou `PredictionLog`; D0; chave de integração. **PARE.**
2. **Portar e medir** (sem ativar): v1 em `apps/predictions/`, `v1_hp.json`, teste de paridade (1e-9), medição real do ajuste e do tempo por jogo, relatório de cobertura. **PARE** com os números.
3. **Congelar o desenho do lacrado:** recalcular o tamanho com o desvio real, escrever a pré-declaração (hipótese, critérios, corte D0, comparações, exclusões) e registrar os hashes (código, hiperparâmetros, protocolo). **PARE** para assinatura do usuário.
4. **Integrar atrás da chave desligada** e provar que, desligada, nada muda; ligar **só no registro do lacrado** (previsões gravadas antes do jogo, sem aparecer no site). **PARE.**
5. **Período de lacrado** (≈ 10 semanas): nenhuma olhada nos resultados; monitorar só a completude do registro.
6. **Abertura única** (script ensaiado em dados de desenvolvimento), relatório e veredito pelos critérios do item 4. **PARE.**
7. **Só se aceitar:** ligar a v1 no placar exato (chave reversível), com aviso de produto; **se rejeitar ou ficar inconclusivo: nada muda** e o resultado é registrado.
