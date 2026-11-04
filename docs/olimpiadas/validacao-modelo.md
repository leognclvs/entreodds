# Validação documental do modelo olímpico

Conferência em 04/11/2026. Foram normalizados **49 resultados, 40 inscrições, 9 unidades competitivas e 8 provas**, em quatro edições e quatro modalidades. Há 12 fontes de dados, 27 representações por edição, três observações estatísticas, três atribuições de medalha, um caso de revisão histórica e dois exemplos de comparação.

O recorte é coerente para continuar o desenho do modelo. Isso não certifica cobertura integral, importação automática, operação ao vivo ou prontidão para produção. Por instrução do usuário, este trabalho se limita a documentação e arquivos de dados.

## Material para revisão

- [Contrato lógico](contrato-dados.md): conceitos, relações, regras de identidade, ausência, medalhas e comparações.
- [Amostras completas em JSON](amostras-normalizadas.json): proveniência, componentes, estados e limites por unidade.
- [Resultados em CSV](resultados-normalizados.csv): 49 linhas para leitura tabular; o JSON mantém os detalhes aninhados.
- [Conferências executadas](validacao-amostras.json): verificações de referências, integridade, cobertura, somas e casos especiais.
- [Fontes complementares](fontes-complementares-normalizacao.json): capturas adicionais; complementa a auditoria original sem alterar seus 28 registros.

## Cobertura exercitada

| Edição e prova | Amostra | Limite |
|---|---|---|
| Paris 2024, 100 m masculino | 8 resultados da final | Final completa; outras fases não coletadas. |
| Tóquio 2020, 100 m masculino | 8 resultados da final | Inclui DNF e DQ; data da final em 2021. |
| Paris 2024, 100 m peito masculino | 8 resultados da final e 3 observações de fases | Final completa no recorte, não todas as baterias. |
| Paris 2024, individual geral feminino da ginástica | 4 das 24 finalistas, com 16 notas de aparelhos | Amostra parcial de uma final. |
| Milano Cortina 2026, patinação masculina | 5 classificações, 5 curtos e 4 livres | Parcial; inclui atleta sem avanço ao livre. |
| Milano Cortina 2026, patinação por equipes | 4 das 10 equipes | Três totais e uma equipe FNR; elencos não coletados. |
| Pequim 2022, patinação masculina | 3 classificações | A tabela-fonte tem 30 entradas, incluindo uma retirada; notas dos segmentos não coletadas. |
| Pequim 2022, patinação por equipes | Referência de decisão de 02/08/2024 | Sem resultados numéricos normalizados; sem supor estado anterior. |

## Casos que orientam o contrato

**Empate e precisão.** Noah Lyles e Kishane Thompson aparecem com 9,79 s, mas a fonte publica 9,784 e 9,789 s para resolver a ordem. Na natação, Adam Peaty e Nic Fink dividem o segundo lugar com 59,05 s. As três medalhas registradas são um ouro e duas pratas; não foi criado bronze.

**Notas e penalidades.** Na ginástica, o total de Rebeca Andrade é 57,932 nesta final do individual geral. A nota de solo de 14,033 já inclui -0,100; a soma dos aparelhos não desconta a penalidade novamente. As quatro somas gerais e os 16 componentes foram conferidos com decimal exato. Números entre parênteses no relatório são posições por aparelho, não penalidades.

**Colocação e pontuação.** Na patinação, as colunas SP/FS da tabela geral indicam posições. Os nove segmentos detalhados conferem elementos + componentes - deduções. Quatro totais gerais conferem curto + livre. A quinta classificação registra apenas o curto; não foi inventado um livre de zero ponto. Pontos coletivos por colocação têm métrica diferente das notas individuais.

**Estatística e resultado.** O relatório World Aquatics de 35 páginas contém um resumo de melhores tempos por fase. Não permite reconstruir sozinho toda a classificação final. Essas três observações ficaram separadas dos resultados. Colunas de melhor reação ou parcial podem corresponder a outros nadadores. A tabela final foi obtida no Olympedia, com pódio corroborado por World Aquatics e Team GB; a origem secundária permanece identificada no conjunto.

**Escolha do relatório.** Para ginástica, o PDF FIG originalmente examinado contém páginas sem extração textual suficiente. A normalização usa o relatório de resultados disponibilizado pela USA Gymnastics, página física 179, documento GARW1AA---------------FNL---------_73H v1.0. Isso melhora a rastreabilidade sem afirmar que o primeiro PDF não contém resultados.

**Representação e revisão.** AIN e ROC foram preservados como códigos publicados, sem conversão automática para país. A decisão histórica da ISU confirma uma ordem coletiva, mas não permite preencher pontos ou versões anteriores. Não houve fusão de pessoas entre edições baseada apenas no nome.

## Conferências e alcance

As verificações foram executadas de forma transitória, sem criar scripts de aplicação ou arquivos de testes. O relatório registra referências entre entidades, hashes das 12 capturas, valores decimais, contagens, exportação CSV, resultados ausentes, empates, aritmética, contexto de edição e restrições de comparação. Essas verificações cobrem a consistência das amostras; não substituem a futura validação de importadores contra novos documentos.

Datas completas de edição, horários, regras de pontuação e elencos que não foram confirmados permanecem ausentes. Não há certificação de latência, transições ao vivo, continuidade de coleta ou conciliação de todo o quadro de medalhas. Disponibilidade pública também não demonstra autorização de redistribuição comercial.

## Próximo passo preparado

O contrato pode orientar um piloto histórico isolado quando a implementação for solicitada. Antes de anunciar cobertura olímpica ampla, ampliar as amostras para confrontos/sets e fases com avanço, resolver composição de equipes e identidade, validar revisões sucessivas, conciliar medalhas e confirmar fonte e condições de uso. **Código, banco, coletores e telas permanecem fora desta etapa.**

## Preservação do código

Esta etapa não criou ou editou arquivos de código da aplicação. A comparação de hashes acompanhou 494 arquivos em apps, config, scripts e frontend/src. Dois arquivos apresentaram alterações durante o intervalo — backend-eo/apps/sofascore/transform.py e backend-eo/apps/sofascore/views.py — sem edição por este trabalho; foram preservados. Portanto, não se afirma que todo o workspace permaneceu imutável. Os artefatos produzidos aqui são documentação e dados de pesquisa.
