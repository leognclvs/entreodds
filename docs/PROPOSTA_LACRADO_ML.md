# PROPOSTA **NÃO ADOTADA** (não assinada, não iniciada): novo lacrado para o finalista da triagem de ML

> **NÃO ADOTADA em 27/11/2026 (decisão do usuário, H111):** não haverá lacrado próprio para o ML. O finalista (regressão logística, 1X2) só será acompanhado de forma **exploratória, sem aprovação possível**, dentro do lacrado da v1, sem efeito no site. O texto abaixo fica apenas como registro.

Escrita em 27/11/2026, depois da triagem (H105). **Nada aqui está em vigor.** Só passa a valer se o usuário autorizar; aí vira um pré-registro com hashes, escrito antes do primeiro jogo avaliado.

## 0. Recomendação antes da proposta
**Não abrir um lacrado próprio para o ML agora.** O único finalista ficou −0,0032 à frente da Elo, com intervalo que inclui zero, depende do bloco O1 para ter sobrevivido, e um lacrado do tamanho abaixo teria só **≈ 15% de chance** de provar alguma coisa se o ganho verdadeiro for o observado. Alternativa barata: **registrar as previsões do C-LR como acompanhamento descritivo dentro do lacrado da v1**, sem decisão própria. A proposta completa vem a seguir, como você pediu.

## 1. Família e hipótese
- **1 teste confirmatório:** C-LR no **1X2** contra a **Elo**, log loss por jogo, jogos de liga. Nível 0,05 (bilateral); com um único teste não há correção.
- Placar, Over 2,5 e Ambos Marcam não entram (nenhum finalista).

## 2. Tamanho
- Desvio **medido** na triagem: 0,2505. Ganho mínimo de interesse: −0,010. Poder 80%: **n = 4.924 jogos de liga** (arredondado para **4.950**).
- Prazo estimado: agosto e setembro de 2026 tiveram ≈ 560 a 660 jogos de liga por mês na base; com pausas de temporada, **≈ 9 a 12 meses**, e **só com a coleta ligada** (depende da sua autorização). Limite proposto: 15 meses a partir de D0; se não completar o n, o resultado é "inconclusivo".

## 3. Modelo congelado
- Regressão logística L2 como no pré-registro v2, **C = 0,01** (o escolhido nos três blocos no 1X2), mesmas variáveis e tratamento de ausentes, re-treino a cada 30 dias só com jogos de data < início do período − 1 dia, a partir do histórico até então.
- A assinar antes de D0: hash do código de previsão (a escrever), das versões do ambiente, da Elo e das entradas Poisson-liga e v1.

## 4. Coleta das previsões e integridade
- Só jogos com início ≥ D0 (a segunda-feira seguinte à assinatura, fora de pausa de seleções). O lacrado e o selo anteriores não são reaproveitados.
- Cada previsão (C-LR, Elo, v1, v0 atual, v0c-xg) é gravada **antes do início do jogo**, com data e hora, e o conjunto recebe hash encadeado por dia. Jogo sem previsão registrada antes não entra.
- Placar inválido (`validador_placar.py`) fica fora, e a lista é publicada. Recomendado corrigir antes o cálculo de gols com pênaltis (H104).
- **Uma única avaliação**, quando o n for atingido; sem olhar resultados parciais.

## 5. Critérios (fixados antes)
- **Aceitar:** IC95% (bootstrap em pares) inteiro abaixo de zero **e** estimativa ≤ −0,010 **e** ECE não pior que o da Elo em mais de 0,01.
- **Rejeitar:** IC95% inteiro acima de zero, ou estimativa ≥ 0.
- **Entre os dois:** inconclusivo; nada muda no site.

## 6. Comparações com o motor do site (descritivas)
- **v0 atual (com zeros), congelado:** commit `04a3ba4` (`predictions/collector.py` `2f3d4edb…2fa9`, `predictions/engine.py` `b6e4327c…f915`).
- **v0c-xg, congelado:** commit `c9c3ba97d049a14699adb2648e197fda87e5fcfd` (hashes na H101).
- Mesmos jogos para todos, restritos aos que o v0 consegue prever (2 jogos anteriores de cada time na temporada); 1X2 tirado da matriz de placares do motor. Relata-se a diferença do C-LR, da Elo e da v1 contra **cada uma das duas** versões, com IC95%, **sem decidir nada** e **sem trocar a referência no meio**.

## 7. O que não muda
Nenhum candidato vai ao site antes do veredito; sem migração e sem dependência no projeto até haver decisão; a coleta segue as regras e autorizações próprias.
