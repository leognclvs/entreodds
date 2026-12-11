# Legibilidade do Studio — auditoria e proposta (Etapa 1, 25/11/2026)

> **Atualização (H49, 25/11/2026):** os mockups foram regenerados com as decisões do usuário. No lugar de "melhor que X% dos times", a célula mostra a **posição** ("3º de 20 times", "3º melhor de 20" onde menos é melhor, "empatado em 10º"); percentil, média da liga, σ, z e IC95% ficam atrás de "detalhes". "3 gols ou mais" é azul neutro. Escala mínima de 13 px (16 px no corpo). Nova página `relacao.html` (Etapa 4). As seções 3 e 4 abaixo descrevem a versão anterior da frase.


Nenhum código do projeto foi alterado e nenhum cálculo muda. Mockups com dados reais da Série A 2026: `index.html`, `destaques.html`, `celula_comparacao.html`, `rankings.html` (nesta pasta).

## 1. Auditoria por tela

Critérios: hierarquia, tamanho de letra (mínimo 13–14 px para informação importante), contraste sobre o fundo creme `#fcfaf3`, português simples, unidade sempre visível, quebra de linha, densidade, consistência, cor nunca como única informação, tela estreita.

Medições feitas no código atual: 20 usos de `text-[9–11px]` nas telas do Studio (os rótulos de campo e cabeçalhos de tabela têm 10 px; as células da comparação 10–11 px); 17 usos de `text-stone-400` (cinza `#a8a29e` sobre o creme tem contraste ≈ 2,4:1; o mínimo aceitável para texto é 4,5:1); `text-stone-500` (≈ 4,6:1) é o limite e é usado em quase toda explicação.

### Comparador
| # | Problema | Prioridade |
|---|---|---|
| C1 | **Célula da comparação com a liga**: 4 a 5 linhas por célula, de 10 a 14 px ("liga 1,33 · σ 0,37", "z +2,6 · P98", "IC95% 1,75–2,85") sem unidade nem explicação; é a informação mais importante da tela e a mais difícil de ler | Alta |
| C2 | Jargão sem tradução na tela (σ, z, P98, IC95%); a explicação só aparece ao passar o mouse (não existe no celular) | Alta |
| C3 | **Faixa Destaques**: rótulos técnicos ("Marcando", "Sem vencer"), pares "0 melhor 6" sem unidade, 12 px cinza, "melhor 13" quebra em duas linhas; não diz que o "melhor" vale só para o recorte | Alta |
| C4 | "20 jogos no recorte", "N jogos encerrados" e "Dados até 24/11" aparecem em 3 lugares com palavras diferentes | Alta |
| C5 | Avisos e notas da tabela (4 linhas de metodologia) em 11–12 px cinza, antes de o usuário ver os números | Média |
| C6 | Cobertura ("34 de 36 jogos com estatísticas") e "amostra pequena" em 10 px; etiqueta âmbar sobre amarelo claro com contraste fraco | Média |
| C7 | Percentil mostrado como "P98": o usuário não sabe se 98 é bom; a barra de 4 px só diferencia por cor (verde/âmbar/cinza), sem texto | Alta |
| C8 | Gráfico de tendência e dispersão: textos de eixo e legenda pequenos; cores como única distinção entre perfis (a dispersão nova já usa formas diferentes) | Média |
| C9 | Cabeçalhos e rótulos de campos em 10 px maiúsculas com espaçamento (ui.tsx), repetidos em todas as telas | Média |
| C10 | Tela estreita: a tabela comparativa tem rolagem horizontal sem indicação; as células com `min-w-36` ocupam toda a largura | Média |
| C11 | "menor = melhor" em 10 px dentro da célula; a seta/cor é o único sinal do sentido da métrica | Média |

### Rankings
| # | Problema | Prioridade |
|---|---|---|
| R1 | Cabeçalho: título técnico ("Maiores · Gols marcados (Média por jogo)") e **3 a 4 parágrafos de metodologia em 12 px** antes da lista | Alta |
| R2 | Coluna "Média por jogo" sem unidade por linha; "Jogos" mostra só "36" ou "35 de 36" sem a palavra jogos | Média |
| R3 | Rodapé "N perfis ranqueados · M ficaram de fora por amostra ou falta de dado (…)" longo e em 12 px | Média |
| R4 | Posição (#) em cinza claro 12 px (`stone-400`), checkbox pequeno e sem explicação do que "marcar" faz | Média |
| R5 | Painel lateral com 10 controles; os mínimos de amostra ficam num `details` pouco visível | Baixa |
| R6 | Tela estreita: a coluna lateral de 320 px empilha, mas a tabela perde colunas por rolagem | Média |

### Destaques da competição
| # | Problema | Prioridade |
|---|---|---|
| D1 | Cartão com título de 10 px maiúsculo, número solto e unidade em 12 px; "em 32 jogos" em 12 px cinza | Alta |
| D2 | "Empate: todos os empatados aparecem" e a nota do cartão (11 px âmbar/cinza) repetidos em cada cartão | Média |
| D3 | Botão "Ver destaques" sem dizer que leva alguns segundos (4 s) | Baixa |

### Cenários, Painéis e Alertas
| # | Problema | Prioridade |
|---|---|---|
| E1 | Cenários: data do jogo em 11 px `stone-400` (contraste 2,4:1); botões de placar de 11 px, pequenos para toque | Alta |
| E2 | Cenários: cabeçalhos de tabela de 10 px maiúsculos; colunas de probabilidade sem explicar o que é cada uma | Média |
| E3 | Painéis (46 linhas): lista simples, textos `stone-500`/`stone-400` para informação útil (data de salvamento) | Baixa |
| E4 | Alertas: formulário com rótulos de 10 px; a regra do alerta ("métrica atingiu o limite") usa chave técnica (`yellowCards`) em vez do nome em português | Média |
| E5 | Aba Studio: contador de alertas em 10 px (bolha vermelha); abas sem indicar qual tem conteúdo novo além da cor | Baixa |

### Transversais
- **T1 (Alta)** Escala de letra única: corpo 16 px; informação importante 14–16 px; auxiliar 13 px; **nada menor que 13 px** (hoje 10–12 px em ~60 pontos).
- **T2 (Alta)** Cores de texto: auxiliar passa de `stone-500` para `stone-600`/`700`; `stone-400` só em elementos decorativos.
- **T3 (Alta)** Unidade sempre visível ("gols por jogo", "jogos", "%"); nome em português no lugar de chave técnica (`expectedGoals` → "Gols esperados (xG)").
- **T4 (Média)** Um só lugar e uma só frase para recorte e data: "Últimos 20 jogos · dados até 24/11".
- **T5 (Média)** Cor nunca sozinha: toda cor de bom/ruim vem com seta ou texto (▲ ▼ ●) e, nos gráficos, formas de marcador diferentes.
- **T6 (Média)** Explicações técnicas sob demanda (`<details>` clicável, que funciona no celular, em vez de só `title`).
- **T7 (Média)** Alvos de toque de pelo menos 40 px nos botões de placar e caixas de seleção.

## 2. Proposta: Destaques (ver `destaques.html`)
- Tabela **Sequência | Agora | Melhor no recorte**, com os rótulos: Jogos sem perder, Vitórias seguidas, Jogos sem vencer, Derrotas seguidas, Jogos sem sofrer gol, Jogos seguidos marcando gol, Jogos seguidos com 3 gols ou mais.
- **Agora** em destaque (20 px, "13 jogos"); **Melhor no recorte** em segundo plano ("6 jogos"; "é a sequência de agora" quando coincide).
- **Cor só para sequência ativa**, com texto junto: verde ▲ "em boa fase" (sem perder, vitórias, sem sofrer gol, marcando), vermelho ▼ "em má fase" (sem vencer, derrotas), azul ● "em andamento" (3 gols ou mais, que não é boa nem má). Sequência zerada: "não está em sequência", sem cor.
- **Uma frase de contexto** acima da tabela: "Sequências nos últimos 20 jogos · dados até 24/11". Sem datas por linha: um `detalhes` "Ver as datas das melhores sequências" no fim.
- Uma linha de rodapé: "‘Melhor no recorte’ vale só para estes 20 jogos, não para a temporada inteira."
- Cartões da competição: título 14 px, número grande com unidade ao lado, dono em destaque, amostra por extenso ("em 36 jogos"); empate e notas viram uma linha única no fim do bloco.

## 3. Proposta: célula da comparação com a liga (ver `celula_comparacao.html`)
- **Valor grande** (26 px) com a unidade ("2,3 gols por jogo").
- **Barra de 10 px com marca no meio** e a frase **"melhor que 97,5% dos times"** (o percentil já virado para o lado bom quando menos é melhor; para métricas neutras: "valor mais alto que X% dos times", em cinza). Texto com ▲ ▼ ●, não só cor.
- **Detalhes sob demanda** (clique em "detalhes"): média dos times da liga, variação típica entre os times (σ), distância da média em desvios (z) e se está acima ou abaixo, faixa plausível da média do time (IC95%) e a base ("36 de 36 jogos").
- "Amostra insuficiente", "Dado em poucos jogos" e "Grupo pequeno" passam a 14 px, com uma frase de ação ("poucos jogos: veja o gráfico").

## 4. Proposta: Rankings (ver `rankings.html`)
Título que diz a pergunta ("Times que mais marcam gols"); uma frase de contexto ("Série A 2026 · todos os jogos · dados até 24/11"); valor com unidade em cada linha; coluna Base com "36 jogos"; texto de 16 px; metodologia atrás de "Como ler este ranking"; rodapé de uma frase ("20 times no ranking"); caixas de seleção de 20 px e botão com o que fará ("Comparar os marcados (ou os 4 primeiros)").

## 5. O que muda, o que fica e esforço

| Item | Muda | Fica igual | Esforço |
|---|---|---|---|
| Escala de letra e cores (T1, T2, `ui.tsx`) | Tamanhos mínimos 13 px e cinza mais escuro em todas as abas | Layout geral, abas, filtros | Pequeno (1 a 2 h) |
| Destaques: sequências | Tabela nova, rótulos, chips, frase única | Dados e cálculos | Pequeno (2 h) |
| Destaques: cartões | Tipografia, unidade, amostra por extenso | Os 12 cartões | Pequeno (1 h) |
| Célula da comparação | Valor grande, barra com frase, `detalhes` | Todos os números, tooltips | Médio (3 a 4 h) |
| Comparador: avisos e notas | Notas atrás de "Como ler", cobertura em 13 px | Texto das regras | Pequeno (1 h) |
| Rankings | Título, contexto, unidade, rodapé, "Como ler" | Filtros e cálculo | Pequeno (2 h) |
| Cenários, Alertas, Painéis | 11 px → 13–14 px, contraste, alvo de toque, nomes em português | Funcionamento | Pequeno a médio (3 h) |
| Relação entre métricas | Rótulos de eixo e legenda em 13 px | Cálculo e gráfico | Pequeno (30 min) |
| Tela estreita | Tabelas com rolagem indicada, células empilhadas | — | Médio (2 h) |
| Ajuda ("o que é percentil/z/σ/IC95%") | Glossário curto em um painel único, ligado aos `detalhes` | — | Pequeno (1 h) |

**Não muda:** nenhum cálculo, nenhuma regra de dado ausente, nenhuma permissão, nenhum endpoint, nenhum dado; textos do CALCULOS.md continuam valendo. Estimativa total: cerca de 2 dias de trabalho, em 3 lotes (A: escala e cores; B: Destaques, célula e Rankings; C: Cenários, Alertas, Painéis e tela estreita). Sem commit, sem dependência nova.

## Pontos para o usuário decidir
1. A frase "melhor que 97,5% dos times" usa o percentil por posto médio (empate conta meio). Para o 1º de 20, o número é 97,5, não 100. Prefere arredondar ("melhor que 97%") ou manter?
2. "Jogos seguidos com 3 gols ou mais" é "em andamento" (azul), nem bom nem ruim. Concorda?
3. Aceita a escala mínima de 13 px (e 16 px no corpo) em todo o Studio, inclusive nas tabelas densas?
