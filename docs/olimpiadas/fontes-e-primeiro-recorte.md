# Fontes olímpicas e primeiro recorte do EntreOdds

Levantamento de 4 de novembro de 2026. Escopo autorizado: identificar fontes, verificar amostras e propor edições/modalidades iniciais. Não foram alterados o banco, o catálogo publicado ou os coletores em execução. Não foram contratados serviços nem solicitadas credenciais.

## Proposta resultante

- **Edições principais:** Paris 2024, para Verão, e Milano Cortina 2026, para Inverno.
- **Histórico comparativo inicial:** Tokyo 2020, começando pelos 100 m do atletismo, e Beijing 2022, começando pela patinação artística masculina. Há amostras históricas consultáveis dessas provas.
- **Primeiro lote de adaptadores:** atletismo, natação, ginástica artística e patinação artística. Os exemplos permitem validar marcas, precisão, notas, fases e resultados acumulados.
- **Segundo lote:** vôlei, curling e esqui alpino, para validar sets, confrontos com parciais e resultados de várias descidas.
- **Hóquei no gelo:** incluído no planejamento; a implantação do coletor fica condicionada à resolução do acesso à fonte, que respondeu HTTP 403 no teste direto.
- **Ao vivo:** preparar o modelo e os testes de reprodução desde o início; liberar atualização pública por modalidade somente após validar acesso e operação da fonte durante um evento. As edições principais já terminaram, portanto esta auditoria não comprova latência ao vivo.

Esta é uma proposta de ordem de implementação, não uma limitação permanente do produto. O catálogo deve permitir todas as modalidades e edições com cobertura validada.

## O que foi efetivamente verificado

Foram consultados diretamente **28 endereços públicos**, com 24 respostas HTTP 200 e quatro respostas recusadas/indisponíveis nessa consulta. Entre os endereços há documentação comercial e índices: HTTP 200 não significa que um feed de dados esteja contratado ou pronto para produção.

Evidências reproduzíveis:

- [Relatório de requisições](auditoria-fontes-2026-11-04.json): URL, redirecionamento, instante UTC, status, tipo, tamanho, hash e verificações de conteúdo.
- [Matriz das modalidades priorizadas](matriz-modalidades.csv).
- [Inventário documental do ODF](inventario-documental-odf.csv).
- [Script da auditoria](../../backend-eo/scripts/audit_olympic_sources.py).

As respostas originais estão no cache local `.collector/olympics-source-audit/`, fora do controle de versão. Foram feitos pedidos comuns, sem autenticação ou tratamento de desafios. O limite por resposta é de 12 MiB. Nenhuma requisição foi feita pelo transporte do Sofascore usado pelo futebol.

Os índices ODF consultados contêm 45 linhas de dicionários para Paris e 18 para Milano Cortina. **São entradas de documentação, não uma contagem de esportes.** Um documento pode atender mais de uma disciplina, e algumas famílias têm documentos diferentes para provas julgadas e cronometradas. O CSV preserva esse fato e não declara disponibilidade de resultados a partir de um dicionário.

## Matriz de fontes

| Fonte | Cobertura constatada | Histórico | Ao vivo | Acesso e decisão |
| --- | --- | --- | --- | --- |
| [COI — ODF Paris](https://odf.olympictech.org/2024-Paris/paris_2024_OG.htm) e [ODF Milano](https://odf.olympictech.org/2026-MiCo/mico_2026_OG.htm) | Dicionários, mensagens e códigos por edição | Referência para interpretar dados de cada edição | Documentação do padrão; feed não acessado | Índices HTTP 200. Usar para orientar o modelo; não equivalem a uma API pública de resultados. [Termos específicos do ODF](https://odf.olympictech.org/index.htm). |
| [Olympics — resultados Paris](https://www.olympics.com/en/olympic-games/paris-2024/results) e [Milano](https://www.olympics.com/en/olympic-games/milano-cortina-2026/results) | Portais oficiais identificados | Referência oficial, mas conteúdo não recuperado pelo teste direto | Não verificado | Ambos responderam HTTP 403 localmente. Não selecionar como coletor principal enquanto o acesso não estiver resolvido. |
| [World Athletics — Paris](https://worldathletics.org/results/olympic-games/2024/the-xxxiii-olympic-games-7153115/men/100-metres/final/result) | Colocação, atleta, delegação, marca, desempate em milésimos e reação na final consultada | [Tokyo também consultado](https://worldathletics.org/results/olympic-games/2021/the-xxxii-olympic-games-7132391/men/100-metres/final/result) | Não verificado | HTTP 200 e resultados presentes. Prioridade alta para adaptador de provas por marca. |
| [World Aquatics — Paris](https://www.worldaquatics.com/competitions/2943/olympic/info) | Índice de relatórios das disciplinas aquáticas | Relatório de natação baixado, 35 páginas, com camada de texto | Não verificado | HTTP 200. Adequado para validar importação histórica de relatórios; a cobertura de cada bateria/start list ainda precisa ser conferida. |
| [Volleyball World — Paris](https://en.volleyballworld.com/volleyball/competitions/volleyball-olympic-games-paris-2024) | Página da edição com resultados e classificação; exemplo de final com parciais identificado na consulta web | Página de Paris consultada | Não verificado | HTTP 200. Parte da apresentação é dinâmica; não foi construído um importador completo de partidas. |
| [FIG — Paris](https://www.gymnastics.sport/site/events/detail.php?id=17041&type=sport) | Índice com livros de resultados | [PDF consultado](https://www.gymnastics.sport/asset.php?id=fidb_16652), 266 páginas, com camada de texto | Não verificado | HTTP 200. Prioridade para notas, aparelhos e acumulado; é necessário selecionar seções e verificar revisões antes de importar. |
| [ISU — Milano](https://www.isuresults.com/results/season2526/owg2026/) | Agenda, inscritos, resultado individual, segmentos e classificação por equipes | [Final masculina Beijing consultada](https://www.isuresults.com/events/owg2022_Men.htm) | O arquivo atual não demonstra atualização durante um evento | HTTP 200. HTML antigo e tabelas aninhadas requerem adaptador próprio; o extrator genérico de linhas não é um importador dessa fonte. |
| [FIS — corrida de Milano](https://www.fis-ski.com/DB/general/results.html?raceid=127540&sectorcode=AL) | Resultado e informações de uma corrida, além de links para listas e relatórios | Uma corrida de 2026 consultada | Não verificado | HTTP 200, resultado identificado. Validar cobertura do restante das provas e descidas em etapa própria. |
| [World Curling — edição](https://worldcurling.org/events/olympics/) e [resultados](https://livescores.worldcurling.org/og/aspnet/current?EventID=0) | Página olímpica, placar final por parciais, classificação e links de programação | Estado final de 2026 consultado | O nome “livescores” não comprova cadência atual | HTTP 200. Viável como próxima amostra de confronto; preservação do arquivo completo e identificadores ainda pendentes. |
| [IIHF — Milano](https://www.iihf.com/en/events/2026/olympic-m/schedule) | Programação e resultados disponíveis na consulta web | Referência de 2026 encontrada | Não verificado | HTTP 403 na requisição direta. Manter como referência e reavaliar acesso ou provedor antes do coletor. |
| [CONI — medalhas Milano](https://www.coni.it/en/italia-team/medals-milano-cortina-2026.html) | Quadro geral disponível na consulta web | Referência para conferir totais | Não verificado | HTTP 503 no teste direto. Não tratar como serviço estável a partir desta amostra. |
| [Olympedia — Paris](https://www.olympedia.org/editions/63/result) e [Milano](https://www.olympedia.org/editions/72/result) | Índices de provas e vínculos de resultados das duas edições | Candidato a apoio de conciliação histórica | Não validado como fonte ao vivo | HTTP 200. Inventário útil; cobertura integral, condições de reutilização e consistência com revisões oficiais precisam ser confirmadas. |

Fontes públicas consultáveis permitem desenvolver amostras e importadores históricos. Esta auditoria de acesso não constitui autorização para republicação nem confirma direitos de redistribuição em escala. Essas condições devem acompanhar a escolha final de cada fonte.

## Candidatos para atualização ao vivo

| Fornecedor | Evidência pública | Limitação relevante | Situação para o EntreOdds |
| --- | --- | --- | --- |
| [PA Media / Press Association — cobertura](https://olympics.pressassociation.io/docs/coverage) | Documenta calendário, participantes, resultados e medalhistas para Paris; [a oferta comercial cita Milano 2026](https://pressassociation.com/what-we-do/data/sports-data) | A [FAQ da v3](https://olympics.pressassociation.io/docs/general-faqs) informa ausência de standings e brackets, embora a página geral de cobertura mencione standings. Confirmar esses recursos por edição e versão. | Primeiro candidato para prova técnica de cobertura ampla, condicionado a credencial e proposta. [Autenticação por API key](https://olympics.pressassociation.io/docs/authentication). Cadência e preço não medidos. |
| [Sportradar — Olympic Medals](https://developer.sportradar.com/more-sports/reference/olympic-medals-overview) | Documenta medalhas de Verão/Inverno e pacotes de esportes | A documentação limita a cobertura esportiva de Inverno a curling e hóquei no gelo; o serviço de medalhas não implica resultados detalhados dos demais esportes. Não oferece trial para a API de medalhas. | Candidato para medalhas e modalidades específicas, sem pressupor uma solução integral de Inverno. A própria página exige conferir a matriz de cobertura. |
| [Gracenote — Sports Data](https://gracenote.com/products/sports-data/) | Oferta atual anuncia dados olímpicos, estatísticas em tempo real e histórico | Não foi demonstrada uma matriz por edição/prova ou um payload autenticado. O endereço antigo da Nielsen redireciona para esta página. | Alternativa para avaliar mediante demonstração e condições de acesso. Cobertura específica não aprovada nesta auditoria. |

Não foram usados tokens, contratados testes ou enviados contatos comerciais. Os valores e as condições aplicáveis ao projeto permanecem desconhecidos. A latência anunciada por um fornecedor é uma declaração dele, não uma medição deste levantamento.

**Sofascore:** a integração existente foi examinada no código e hoje está restrita ao futebol e às ligas/temporadas selecionadas. Ela não foi expandida nem utilizada para sondar outros esportes. Sua eventual cobertura olímpica exige uma auditoria separada por modalidade; não foi adotado como fonte multiesportiva nesta proposta.

## Modalidades e edições para começar

| Edição | Modalidade | Dados/amostra verificados | Família a validar | Ordem proposta |
| --- | --- | --- | --- | --- |
| Paris 2024 | Atletismo | Final dos 100 m masculinos; colocação e precisão além dos centésimos | Marca, desempate e classificação | Lote 1 |
| Paris 2024 | Natação | Relatório oficial de resultados em PDF | Tempo e relatórios históricos | Lote 1 |
| Paris 2024 | Ginástica artística | Livro de resultados identificado e PDF acessível | Notas, aparelhos e acumulado | Lote 1 |
| Milano Cortina 2026 | Patinação artística | Resultado individual, segmentos, agenda e pontos por equipe | Notas, fases e agregado | Lote 1 |
| Paris 2024 | Vôlei | Página com classificação e exemplo de final com sets | Confronto e parciais | Lote 2 |
| Milano Cortina 2026 | Curling | Placar final por ends e classificações | Confronto, parciais e grupos | Lote 2 |
| Milano Cortina 2026 | Esqui alpino | Uma corrida com resultado e relatórios associados | Tempo, descidas e acumulado | Lote 2 |
| Milano Cortina 2026 | Hóquei no gelo | Página de programação localizada; requisição direta recusada | Confronto, períodos, grupos e chave | Após resolver acesso |

As amostras masculinas ou de finais foram escolhidas para validar estrutura e acesso. Elas não comprovam que todas as categorias, fases e participantes já estejam cobertos. Cada modalidade só pode ser marcada como completa após conciliar o programa da edição e a totalidade dos resultados esperados.

Tokyo 2020 e Beijing 2022 entram no primeiro lote de comparação apenas nas provas verificadas. Expandir outras provas exige a mesma conferência. Para Tokyo, manter o ano oficial 2020 e as datas reais de competição em 2021, como evidencia a página da World Athletics.

LA28 pode entrar depois como edição futura e programa confirmado, com atualizações de agenda/inscritos conforme a fonte. Não copiar o programa de Paris: [o COI aprovou esportes adicionais para essa edição](https://www.olympics.com/ioc/news/ioc-session-approves-la28-s-proposal-for-five-additional-sports). Este levantamento não validou um calendário operacional completo de LA28 nem um feed de Alpes 2030.

## Casos reais que precisam orientar a implementação

1. **Precisão e colocação independentes.** Na [final de 100 m de Paris](https://worldathletics.org/results/olympic-games/2024/the-xxxiii-olympic-games-7153115/men/100-metres/final/result), os dois primeiros têm 9,79 s na apresentação em centésimos, com desempate em milésimos. Guardar colocação oficial, precisão, medida e texto original separadamente; não recalcular empate pelo valor arredondado.
2. **Revisões posteriores.** A [ISU confirmou em agosto de 2024 a classificação revista da prova por equipes de Beijing 2022](https://isu-d8g8b4b7ece7aphs.a03.azurefd.net/isudamcontainer/uploads/images/press/pressreleases/ISU_Statement_-_OWG_Beijing_2022_%E2%80%93_Final_ranking_confirmed.pdf). Um PDF de 2022 pode representar um estado anterior. Registrar versão, validade, fonte e substituição de resultados; conferir a última decisão antes de compor medalhas.
3. **Equipe e atleta são níveis distintos.** A [classificação por equipes da ISU](https://www.isuresults.com/results/season2526/owg2026/TEC001RS.htm) reúne pontos de segmentos. A colocação da equipe não é a soma simples das colocações dos atletas. Medalhas coletivas precisam de uma atribuição por inscrição e vínculo aos beneficiários.
4. **Estado de uma página não é estado de cada competição.** A programação da IIHF pode expor rótulos de templates como “live” junto de resultados arquivados. O parser precisa de dados de estado próprios e confirmados, não da ocorrência de uma palavra no HTML.
5. **Mudanças de regras.** Comparar pontos de patinação/gimnástica entre edições exige identificar o regulamento. A primeira comparação deve mostrar resultados oficiais, edição e contexto, sem apresentar escalas diferentes como diretamente equivalentes.

## Normalização documental concluída

As amostras e os contratos dos itens 1 e 2 abaixo foram produzidos em 04/11/2026: [validação do recorte](validacao-modelo.md), [contrato lógico](contrato-dados.md) e [dados normalizados](amostras-normalizadas.json). A validação cobre os exemplos escolhidos. Por orientação do usuário, a implementação dos itens seguintes não foi iniciada nesta etapa.

## Sequência de trabalho

1. Criar um conjunto pequeno de amostras normalizadas das quatro modalidades do lote 1, com proveniência e conferência manual. Converter apenas os relatórios e trechos necessários, preservando o original e sua versão.
2. Definir os contratos de edição, prova, inscrição, unidade competitiva, resultado e atribuição de medalha. Os exemplos de fases e acumulado precisam caber no contrato antes de criar telas.
3. Implementar importadores históricos isolados e uma tela de conferência administrativa. Nenhum estado de uma prova pode ser inventado a partir do horário previsto.
4. Construir navegação Verão/Inverno, edição, calendário e resultados dessas provas; indicar a cobertura disponível por modalidade e fase.
5. Conciliar medalhas por prova com uma fonte completa da edição. O quadro geral só deve ser apresentado como completo quando os totais e todas as atribuições estiverem reconciliados; somar só o lote piloto produziria um quadro parcial.
6. Testar o protocolo de atualização com reprodução de mensagens/snapshots arquivados, identificada como teste interno. Depois, validar a fonte ao vivo autorizada, reconexão, atraso, término e revisão durante uma competição real. Uma reprodução histórica não certifica latência real.
7. Expandir o segundo lote, o histórico e as comparações do Studio. Comparações entre edições devem informar mudanças no programa e a base usada.

Para a prova técnica comercial, o roteiro está definido: exigir uma amostra por família de resultado, lista de provas/edições cobertas, revisões, limites e cadência, armazenamento de histórico e uso no site. Não é necessário contratar um provedor para começar a validar o modelo com as amostras públicas já encontradas.
