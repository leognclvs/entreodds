# Olimpíadas no EntreOdds — proposta inicial

Estado: planejamento para discussão. Nenhuma alteração no catálogo, nos coletores ou nas telas foi realizada por esta proposta.

## Objetivo

Adicionar Jogos Olímpicos de Verão e de Inverno com navegação por edição, calendário, resultados, participantes e medalhas. A cobertura detalhada de cada modalidade deve acompanhar a disponibilidade de dados comprovada.

Direção indicada pelo usuário: contemplar as três frentes — visão geral, cobertura ao vivo e histórico com comparações entre edições. A resposta “123” foi interpretada como escolha das três opções. O escopo de produto inclui todas; a implementação deve ser feita por etapas, conforme a cobertura das fontes for comprovada.

## Escopo consolidado

| Frente | Entrega esperada | Condição para disponibilizar |
| --- | --- | --- |
| Visão geral | Edições de Verão/Inverno, modalidades, calendário, resultados e medalhas | Programa e resultados conferidos com as fontes |
| Ao vivo | Provas em andamento, resultados parciais, classificação e avanço quando disponíveis | Fonte com atualização validada, estados provisórios identificados e recuperação de falhas testada |
| Histórico e comparações | Consulta a edições anteriores, trajetórias de atletas/delegações e comparação de resultados equivalentes | Identidades conciliadas, unidades compatíveis e regras de cada edição registradas |

As três frentes devem compartilhar a mesma base. Resultados ao vivo precisam preservar atualizações e permitir consolidação como histórico após confirmação. A interface deve mostrar quais informações estão disponíveis em cada prova, sem apresentar ausência de cobertura como ausência de competição.

O [levantamento de fontes e primeiro recorte](olimpiadas/fontes-e-primeiro-recorte.md) foi concluído em 4 de novembro de 2026, com requisições diretas, matriz de modalidades e inventário documental. A proposta começa por Paris 2024 e Milano Cortina 2026; Tokyo 2020 e Beijing 2022 fornecem as primeiras amostras de comparação histórica. A próxima atividade é normalizar amostras reais para validar os contratos de dados. Cobertura integral e acesso ao vivo continuam condicionados à validação da fonte por modalidade.

## Experiência proposta

Uma seção **Olimpíadas**, com os seletores **Verão / Inverno** e **Edição**, seguida pelas áreas:

- Visão geral: destaques, agenda do dia, finais e medalhas.
- Calendário e resultados: filtros por data, esporte, disciplina, prova, categoria, delegação e situação.
- Modalidades: cards e acesso às provas presentes na edição selecionada.
- Quadro de medalhas: classificação geral e recorte por modalidade, com critério de ordenação explícito.
- Brasil: agenda, participantes, resultados e medalhas; outras delegações usam a mesma estrutura.
- Atletas e equipes: inscrições, participações e resultados por edição.

Os filtros devem respeitar uns aos outros: uma edição mostra seu próprio programa e seus participantes. Verão e Inverno têm edições distintas, mesmo quando compartilham o ano. Comparações históricas precisam identificar a edição, a prova e eventuais mudanças nas regras.

## Estrutura dos dados

Hierarquia proposta:

**Jogos → edição → esporte → disciplina, quando houver → prova → fase/bateria/confronto → inscrições e resultados.**

O COI distingue esporte, disciplina e prova. O programa precisa ser associado a cada edição, para admitir inclusões, exclusões e mudanças ao longo do tempo.

Entidades necessárias:

- Edição: tipo, ano oficial, sede, datas reais, fuso, situação e fontes. Ano oficial e datas são campos independentes.
- Esporte e disciplina: identificadores estáveis, nomes e vínculos com as fontes.
- Prova da edição: categoria, distância/peso quando aplicável, formato, regras de resultado e programa de fases.
- Delegação: código e representação naquela edição; país é um vínculo opcional. A estrutura precisa admitir delegações especiais.
- Atleta e equipe: identidade e composição da inscrição naquela edição; representação não deve ficar fixada para todo o histórico do atleta.
- Inscrição: atleta, dupla, revezamento ou equipe participante de uma prova.
- Sessão competitiva: fase, bateria, corrida, apresentação ou confronto, com horário e situação.
- Resultado: colocação, medida e unidade, precisão, texto original, desempate, situação e confirmação da fonte.
- Medalha: atribuição à inscrição/delegação na prova, com vínculo aos atletas beneficiários.

Uma medalha coletiva deve contar uma vez no quadro da delegação, com os integrantes identificados separadamente. Empates, medalhas compartilhadas, desclassificações e revisões precisam de representação explícita. Uma bateria classificatória não concede medalhas por ser encerrada.

## Apresentações por formato

| Formato | Exemplos para validar | Apresentação |
| --- | --- | --- |
| Confronto | Futebol, hóquei no gelo | Placar, fase, grupos e chaveamento |
| Sets ou parciais | Vôlei, tênis | Resultado geral e parciais |
| Tempo ou marca | Natação, atletismo, esqui | Lista de participantes, marcas, classificação e avanço |
| Notas e tentativas | Ginástica, patinação artística, saltos | Componentes do resultado, tentativas e classificação |
| Classificação acumulada | Provas combinadas e de várias etapas | Resultados das etapas e classificação geral |

Essa tabela é uma proposta de famílias de apresentação. Cada prova ainda exige confirmar suas regras: dentro de um mesmo esporte, vencer pode depender de um tempo menor, uma marca maior ou uma pontuação específica.

## Integração com a aplicação atual

O catálogo e os tipos atuais pressupõem futebol: `Match` guarda dois times e dois placares; `MatchListItem` segue esse formato; o carregador de placares consulta futebol. O motor de probabilidades também usa modelos próprios desse contexto.

Recomendo um módulo olímpico com suas próprias inscrições, sessões e resultados. Autenticação, aparência, notícias, cache, administração e supervisão de processos podem ser aproveitados. Componentes visuais podem ser compartilhados quando seus formatos coincidirem.

Os coletores olímpicos devem ter filas, limites e monitoramento próprios, para que problemas em uma modalidade não interrompam as demais ou o futebol. Registrar fonte, atualização, estado provisório/final e correções recebidas. Publicar apenas estados confirmados; horário previsto, sozinho, não prova início ou término.

Comparações no Studio entram depois da definição das métricas de cada modalidade. Probabilidades exigem modelos e validação próprios antes de serem disponibilizadas.

## Dados: primeira etapa de validação

Resultado desta etapa: [relatório e proposta de recorte](olimpiadas/fontes-e-primeiro-recorte.md), [matriz de modalidades](olimpiadas/matriz-modalidades.csv) e [evidências de acesso](olimpiadas/auditoria-fontes-2026-11-04.json). Uma resposta HTTP 200 ou a existência de um dicionário não certifica cobertura completa, operação ao vivo ou condições de redistribuição.

Avaliar fontes do COI/Olympics, organizadores, federações e provedores com cobertura demonstrável. O Sofascore pode ser avaliado por esporte, sem pressupor cobertura olímpica completa.

Produzir uma matriz por edição/modalidade com:

- calendário, inscritos, fases e resultados disponíveis;
- medalhas, revisões e dados históricos;
- cobertura ao vivo, frequência e estabilidade de atualização;
- identificadores, forma de acesso, condições de uso e eventual custo.

Para validar a estrutura, selecionar uma edição de Verão e uma de Inverno e examinar exemplos de confronto, sets, tempo, nota e classificação acumulada. A escolha das edições depende da prioridade do produto e da cobertura comprovada.

## Sequência sugerida

1. Prioridades consolidadas e levantamento inicial de fontes concluído; proposta de edições/modalidades registrada no relatório.
2. Recorte documental validado com 49 resultados de quatro modalidades e quatro edi??es: [evid?ncias e limites](olimpiadas/validacao-modelo.md), [contrato l?gico](olimpiadas/contrato-dados.md). Expandir para formatos ainda n?o exercitados. Implementa??o permanece pendente por orienta??o do usu?rio.
3. Construir edição, modalidades, calendário, resultados e medalhas.
4. Acrescentar perfis, recorte Brasil e detalhes das provas já cobertas.
5. Habilitar atualização ao vivo por modalidade após testar a fonte e a recuperação de falhas.
6. Expandir o histórico e as comparações do Studio.

Critérios para a primeira entrega: filtros coerentes; verão/inverno e edições identificados; resultados reproduzindo a fonte; medalhas coletivas sem duplicação; fases e estados provisórios claros; coleta recuperável após interrupções; apresentação adequada no celular.

## Referências

- [COI: distinção entre esporte, disciplina e prova](https://www.olympics.com/ioc/faq/sports-programme-and-results/the-olympic-programme-comprises-sports-disciplines-and-events-what-is-the-difference-between-the-three).
- [COI: onde encontrar resultados e medalhistas](https://www.olympics.com/ioc/faq/sports-programme-and-results/where-can-i-find-the-medallists-and-results-of-the-olympic-games). A existência de resultados publicados não comprova acesso automatizado ou cobertura ao vivo.
- Código local consultado: `backend-eo/apps/catalog/models.py`, `backend-eo/apps/sofascore/client.py`, `backend-eo/apps/sofascore/models.py`, `frontend-eo/src/types/catalog.ts` e `frontend-eo/src/lib/navigation.ts`.
