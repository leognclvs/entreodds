# Contrato lógico de dados olímpicos

Revisão documental de 04/11/2026. Este documento define conceitos e regras para uma futura implementação. Não cria modelos de banco, endpoints, importadores ou componentes de tela. Os nomes de campos dos [exemplos normalizados](amostras-normalizadas.json) são um vocabulário de trabalho, não uma API aprovada.

## Escopo e relações

A estrutura deve atender Verão e Inverno sem adaptar todas as modalidades ao formato de partida de futebol. O recorte foi exercitado com atletismo, natação, ginástica artística e patinação artística. Confrontos, sets, baterias com repescagem e classificações por múltiplas rodadas ainda exigem amostras adicionais antes de se declarar o modelo suficiente para todas as modalidades.

| Conceito | Conteúdo e tipo lógico | Relações e regras |
|---|---|---|
| Edição | Identificador, nome, ano oficial inteiro, Verão/Inverno, datas reais quando confirmadas | Uma edição contém várias provas. Ano oficial não é deduzido da data: Tóquio 2020 teve a final amostrada em 2021. Datas ausentes permanecem nulas. |
| Esporte e disciplina | Identificadores próprios, nomes e códigos publicados, associação à edição | Manter a hierarquia e o programa por edição. Não assumir que disciplina, esporte e prova são sinônimos ou que a taxonomia é permanente. A amostra registra a modalidade e seu código; a hierarquia completa não foi normalizada. |
| Prova | Edição, disciplina, categoria, tipo de inscrição, parâmetros, métrica e versão do regulamento | Ex.: 100 m masculino ou individual geral feminino. Distância, estilo, aparelhos e formato são atributos específicos; não esconder diferenças sob uma unidade genérica de medida. |
| Fase | Etapa da prova: eliminatórias, semifinal, final ou equivalente | Uma fase pode conter várias unidades competitivas. Fase e bateria não são a mesma entidade. A amostra identifica fases por unidade; uma entidade independente pode ser necessária em formatos mais extensos. |
| Unidade competitiva | Uma corrida/bateria, segmento, confronto, tentativa ou classificação agregada; fase e tipo explícitos | Pertence a uma prova. Uma classificação pode referenciar resultados de outras unidades. Não tratar uma classificação acumulada como uma execução adicional do atleta. |
| Inscrição | Participação individual, dupla ou equipe numa prova; nome original, identificador da fonte, delegação e número de peito quando disponíveis | Uma inscrição tem vários resultados, em unidades distintas. Separar inscrição de pessoa e clube. Não criar identidade global com base apenas no nome. |
| Delegação/representação | Código original, sistema de códigos, edição, tipo de representação; vínculo a país apenas quando confirmado | Código publicado não é automaticamente ISO de país. Preservar AIN e ROC com contexto da edição; não reescrever como país. |
| Pessoa e composição | Pessoa identificada por fontes e vínculos de identidade revisáveis; elenco associado à inscrição com vigência | Elenco ausente é desconhecido. Não atribuir medalhas individuais a integrantes não confirmados. Nas amostras, identidades globais e elencos permanecem nulos. |
| Resultado | Inscrição, unidade, classificação oficial, estado, medição, detalhes, fonte e versão | Resultado é uma observação versionável, não um placar mutável sem histórico. Deve haver uma projeção vigente por inscrição/unidade, mantendo versões anteriores. |
| Observação estatística | Métrica, escopo, fase, sujeito quando conhecido e fonte | Melhor tempo da fase não equivale ao resultado completo de uma bateria. Não gerar classificação ou medalha com base nisso. |
| Atribuição de medalha | Prova, inscrição, tipo, delegação, fonte, vigência e beneficiários confirmados | Uma medalha coletiva conta uma vez para a delegação; beneficiários individuais são vínculos separados. Empates podem gerar múltiplas medalhas do mesmo tipo. |
| Fonte e captura | URL/identificador, data da coleta, hash, arquivo original, localizador e natureza da fonte | Todo dado publicado precisa ser rastreável. HTTP 200 não demonstra completude ou direito de redistribuição. |
| Cobertura | Escopo da edição/prova/unidade, contagem na fonte e na amostra, lacunas e evidência | Uma final completa não torna a modalidade ou edição completa. Filtros e totais devem respeitar o recorte efetivamente disponível. |

## Medições, notas e classificação

Valores decimais devem preservar a exatidão publicada: nas amostras, strings decimais; numa futura persistência, tipo decimal adequado. Guardar valor original, valor normalizado, unidade, identidade da métrica e resolução publicada. Uma resolução de 0,01 s descreve a apresentação da fonte, não a incerteza do instrumento.

A classificação oficial tem precedência sobre uma ordenação calculada. No atletismo de Paris, dois valores publicados de 9,79 s têm posições diferentes, resolvidas por 9,784 e 9,789 s. Na natação amostrada, dois atletas dividem efetivamente o segundo lugar. Não fabricar desempates, posição 3 ou bronze.

Pontos de julgamento, pontos por colocação e posições ordinais são conceitos distintos. Na tabela geral da patinação, SP/FS são colocações; os detalhes dos segmentos contém pontuações. Para equipes, a classificação acumula pontos por colocação. Cada família exige uma métrica própria, ainda que a interface use a palavra “pontos”.

Componentes devem guardar significado e sinal da penalidade da fonte. Na ginástica amostrada, a nota final de cada aparelho já inclui a penalidade; o total soma essas notas finais. Na patinação, a fórmula conferida é elementos técnicos + componentes do programa - deduções. Não aplicar penalidades duas vezes nem estender automaticamente essas fórmulas a outras provas.

## Ausência, progressão e estados

Separar estado operacional da unidade, estado oficial do resultado e progressão da inscrição. Uma prova terminada pode conter atleta desclassificado, desistência ou inscrição sem avanço. Um atleta sem livre pode ter nota válida no curto.

| Informação publicada | Tratamento |
|---|---|
| DNF / DQ | Estado específico, valor numérico nulo; preservar texto original. |
| FNR / não avançou | Preservar estado e posições publicadas; segmentos não disputados ficam ausentes. Não criar pontuação zero. |
| Célula vazia | Preservar nulo e contexto: não coletado, vazio na fonte ou não aplicável. Esses motivos não são intercambiáveis. |
| Zero explícito | Valor zero, distinto de ausência. |
| Empate confirmado | Posição compartilhada e grupo de empate; medalhas conforme fonte. |
| Provisório, final ou corrigido | Usar apenas estado confirmado pela fonte e com proveniência; nunca inferir só pelo horário. |

Os estados operacionais futuros poderão incluir agendado, em andamento, interrompido, adiado, cancelado e encerrado, com o estado original da fonte preservado. O mapeamento e as transições precisam de validação por modalidade. Todas as unidades desta amostra são snapshots publicados; nenhuma comprova coleta ao vivo. Horários previstos e reais não confirmados permanecem nulos.

## Identidade, revisões e medalhas

Separar identificador interno, identificador publicado e aliases. Mudança na grafia, delegação ou nome da equipe não autoriza criar ou fundir pessoas automaticamente. Os identificadores deste conjunto são locais à pesquisa e não devem ser adotados como chaves de produção.

Guardar separadamente data do evento, data de publicação/decisão, instante da captura e vigência da versão quando conhecidos. Uma correção não apaga a versão anterior: registra vínculo de substituição e recalcula projeções afetadas, incluindo medalhas e comparações. Ausência de uma versão anterior na coleta não permite inventá-la.

O comunicado ISU de 02/08/2024 confirma a ordem EUA, Japão e ROC para a prova coletiva de Pequim. É uma referência histórica de decisão: não informa nesta amostra pontos, conteúdo integral das versões anteriores ou entrega efetiva das medalhas. O mecanismo de revisão ainda não foi implementado ou testado.

Quadro de medalhas exige conciliação de todas as atribuições no escopo anunciado. Somar o piloto de quatro modalidades não produz um quadro geral da edição. Medalhas individuais dos integrantes de uma equipe não multiplicam a contagem da delegação.

## Filtros e comparações futuras

A seleção Verão/Inverno → edição → esporte/disciplina → prova/fase deve limitar participantes e resultados às inscrições existentes naquele recorte. A lista precisa distinguir ausência de participação de ausência de cobertura. Comparações podem manter recortes independentes para permitir edições e modalidades diferentes; isso não torna todas as métricas comparáveis.

Comparar valor numérico exige compatibilidade de definição da prova, unidade, parâmetros, fase e regulamento. Tempos de corrida e natação não se tornam equivalentes por serem medidos em segundos. Resultados dos vencedores dos 100 m podem ser apresentados por edição, com diferença descritiva entre marcas publicadas; isso não representa evolução pessoal de um atleta.

Notas de patinação de Pequim e Milano Cortina podem aparecer lado a lado com seus contextos. Um ranking conjunto por notas permanece bloqueado até validar regulamentos e equivalência. Regras desconhecidas devem ser declaradas, sem preencher uma versão arbitrária.

## Condições antes da implementação

O recorte demonstrou que os conceitos comportam os exemplos escolhidos. Ainda precisam de evidência: confrontos e sets; baterias, tentativas e avanços; revisão com versões sucessivas completas; composição de equipes; catálogo e medalhas completos; direitos de uso; fonte de atualização ao vivo e recuperação de falhas. Essas pendências são critérios do projeto, não funcionalidades já entregues.

Ver [validação e limites](validacao-modelo.md), [dados normalizados](amostras-normalizadas.json) e [fontes do primeiro recorte](fontes-e-primeiro-recorte.md).
