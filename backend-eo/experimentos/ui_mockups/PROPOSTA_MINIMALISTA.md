# Studio minimalista — diretrizes, auditoria e mockups (Etapa 1, 25/11/2026)

Nenhum código do projeto foi alterado e nenhum cálculo muda. Mockups: `index.html` → `min_comparador.html`, `min_rankings.html`, `min_relacao.html`, `min_cenarios.html` (nesta pasta). "Atual" usa o **CSS compilado do app de hoje** (`atual.css`, cópia do build), com as mesmas classes; "Minimalista" é a proposta. Dados reais da Série A 2026.

## 1. Diretrizes

| Tema | Hoje | Diretriz |
|---|---|---|
| Tipografia | corpo 16 px, números 26–28 px, títulos 24 px serifados, rótulos em CAIXA-ALTA espaçada | corpo **14 px**; secundário **13 px** (nunca menos); títulos de seção 15 px, da tela 18 px, sem serifa gigante; números com `tabular-nums`; só **2 pesos** (400 e 600) |
| Espaçamento | paddings de 16–24 px, linhas de tabela de 40–60 px | escala **4/8/12/16**; linhas de tabela de **32 px**; cartões sem moldura e com 8 px de respiro |
| Cor | verde, âmbar, vermelho, azul, bordas coloridas, selos em pílula | **uma cor de destaque** (azul só em links); verde/vermelho/azul **só quando significam algo**, sempre com símbolo (▲ ▼ ●) |
| Molduras | caixa dentro de caixa (cartão dentro de seção dentro de painel) | **linhas divisórias** de 1 px no lugar de molduras; nenhum cartão dentro de cartão |
| Estrutura | vários cartões por assunto | **tabela primeiro**: 1 tabela única por assunto; cartões só para os destaques da competição, em grade de 4 por linha |
| Informação secundária | σ, z, IC, metodologia, datas sempre visíveis ou em 3–4 linhas por célula | **sob demanda**: dica ao passar o mouse e "Como ler esta tela" |
| Avisos | várias frases repetidas por bloco | **um** bloco recolhível "Como ler esta tela" por aba |
| Filtros | painel de 22 rem com 12 controles, textos de ajuda longos | painel de **232 px**, seções recolhíveis (Recorte, Perfis, Jogos, Avançado), selects de 28 px, perfis como etiquetas, ajuda por dica |
| Rótulos | "RECORTE DA ANÁLISE", "PERFIS · 2 SELECIONADOS" | curtos, em caixa normal ("Recorte", "Perfis · 2") |

Os rótulos aprovados continuam com o mesmo sentido: "Jogos sem perder", "Jogos seguidos marcando gol" etc.; "o melhor de 20 times", "2º melhor de 20", "empatado em 7º"; a frase de intensidade com a regra de incerteza; a regra de 3 jogos para ▲▼●; "dados até DD/MM". A **escala mínima passa de 13 px para 13 px no secundário e 14 px no corpo** (era 16 px): é uma mudança em relação à H49 item 3 ("16 px no corpo"), pedida agora; os 13 px mínimos continuam.

## 2. Auditoria tela a tela e efeito esperado

Alturas **medidas** com o Edge (janela de 1366 px, que dá 1.342 px de conteúdo), página inteira, dados reais. Onde não há mockup, não invento número.

### Comparador (9.740 px → 2.322 px, −76%)
| Parte | Problema | O que muda | Antes → depois |
|---|---|---|---|
| Filtros | 12 controles empilhados, 2 parágrafos de ajuda, 22 rem de largura | seções recolhíveis, selects de 28 px, perfis como etiquetas, ajuda só por dica, "Selecionar todos" e "Limpar" em uma linha | 1.225 → 786 px (−36%); largura 352 → 232 px |
| Cabeçalho e botões | parágrafo de metodologia + "Dados até" + campo de nome do painel + 3 botões grandes | uma linha: perfis · recorte · dados até + botões pequenos; metodologia em "Como ler esta tela" | 109 → 28 px |
| Perfis | legenda com bolinha, "N jogos no recorte" e contexto em 2 linhas por perfil | vira parte do título e das colunas da tabela | 48 → 0 px |
| Destaques | 7 cartões × 2 perfis em grades de 3, cada um com borda, número de 28 px, selo e frase | **uma tabela compacta**: 7 linhas × (Agora, Melhor) por perfil, "—" sem sequência, ▲▼● só a partir de 3 jogos, datas na dica, 1 linha de contexto | 1.205 → 338 px (−72%) |
| Comparação com a liga | 54 linhas de ~150 px: valor de 26 px, barra, posição, "detalhes" aberto na própria célula | linha de 32 px: valor, ▲▼● + posição; média da liga, σ, z, percentil e IC na dica; unidade ao lado do nome da métrica | 8.067 → 1.815 px (−78%) |
| Gráfico de tendência | 600×220 com legenda e título grandes | mantido, com o título na mesma linha; **não está nos mockups** | sem medição |
| Relação entre métricas | ver abaixo | — | — |

### Rankings com cartões da competição (1.911 px → 842 px, −56%)
| Parte | Problema | O que muda | Antes → depois |
|---|---|---|---|
| Painel e botões | 10 controles empilhados, "Mínimos de amostra" escondido | mesmas seções recolhíveis do Comparador | (o painel acompanha a altura da tabela, sem medida própria) |
| Lista | título de 24 px, 3 linhas de contexto, linhas de ~48 px, "Base" e unidade repetidas | título de 15 px + contexto na mesma linha, linhas de 32 px, "Como ler" recolhido | cabeçalho+tabela 746 → ~420 px (estimativa; o bloco do mockup mistura filtros e lista) |
| Cartões da competição | 12 cartões em 3 colunas, cada um com moldura, número de 28 px, "em N jogos" e notas | **grade de 4 por linha**, sem moldura, só linha divisória | 893 → 309 px (−65%) |

### Relação entre métricas (2.302 px → 814 px, −65%)
Dois blocos (jogo a jogo e entre times) com seletores em 3 colunas, botão, gráfico de 760×400, dois números de 24 px em colunas e notas. Proposta: seletores em uma linha, gráfico de 520×300 ao lado do resultado, Pearson e Spearman numa mini-tabela de 2 linhas (valor e faixa), frase de intensidade em destaque, notas em "Como ler", alerta de relação mecânica numa linha com ⚠. Bloco: 334 px cada.

### Cenários (1.706 px → 1.274 px, −25%)
Lista de jogos com 3 botões de 40 px por linha e campos de 56 px (linha de ~48 px, rolagem de 384 px) → linhas de 32 px com segmentado "Casa | Empate | Fora" e dois campos de 40 px; tabela de chances com linhas de 32 px (806 → 696 px). **Ganho menor** porque a lista rola em altura fixa (420 px na proposta, 384 px hoje): o ganho é de densidade, não de tamanho da tela.

### Painéis e Alertas (sem mockup; estimativa qualitativa)
Painéis: cartões em 2 colunas com título serifado e botão grande → **tabela de uma linha por painel** (nome, recorte, data, Abrir, Excluir). Alertas: formulário com seletores de 40 px e lista em cartões → formulário em uma linha e **tabela** dos alertas. Efeito esperado: ordem de grandeza de −50% de altura (a confirmar quando for implementado).

### Barra do Studio
O título "Studio de futebol" (serifado, 30 px) com linha de "Premium · análise esportiva" e abas em caixa-alta com padding de 16 px → "Studio" de 18 px na mesma linha das abas (texto normal, sublinhado na ativa): **~120 px → ~42 px** em todas as telas.

## 3. O que fica igual
Todos os cálculos, regras de dado ausente, permissões, endpoints, dados, textos aprovados (rótulos, posição, frases de intensidade, regra de 3 jogos) e o conteúdo das dicas (apenas movido para "ao passar o mouse" e "Como ler"). A versão para telas estreitas segue como está.

## 4. Implementação (depois da aprovação), em lotes
1. **Base** (`ui.tsx`, `shared.ts`, `Studio.tsx`): escala tipográfica, espaçamentos, cores, barra do Studio, componentes de filtro compacto e "Como ler esta tela". ~0,5 dia.
2. **Comparador**: filtros, cabeçalho, tabela de Destaques, tabela da comparação com a liga (com dicas), gráfico. ~1 dia.
3. **Rankings e cartões**: tabela compacta e grade de 4. ~0,5 dia.
4. **Relação entre métricas** e **Cenários**. ~0,5 dia.
5. **Painéis e Alertas** em tabela. ~0,5 dia.
Sem mudança de backend, sem migração, sem dependência nova; `tsc` e `vite build` a cada lote; sem commit sem sua autorização.

## 5. Observações dos mockups
- Na tabela da comparação aparecem **rótulos em inglês** vindos do catálogo ("Errors lead to a goal", "Distance covered by outfield players", "Penalty saves", "Through balls"). Não é da revisão visual, mas fica visível no mockup; sugiro uma limpeza de rótulos separada.
- A coluna "Pré-Libertadores" etc. dos Cenários vem do modelo; só mudou a forma.
- O "Atual" não inclui o cabeçalho e o menu do site (fora do Studio) nem o gráfico de tendência.
