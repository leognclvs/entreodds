# Coleta histórica de odds

Escopo confirmado em 05/11/2026: campeonatos do EntreOdds com pelo menos quatro
edições cadastradas. A edição atual conta para esse requisito; somente suas
partidas já encerradas entram na coleta. O recorte inicial é Bundesliga,
2. Bundesliga e 3. Liga, edições 23/24, 24/25, 25/26 e 26/27.

## Execução local

Com o Chrome de coleta conectado na porta 9222 e acesso normal à Oddspedia:

```powershell
cd backend-eo
python manage.py export_odds_training_scope --output ../.collector/oddspedia-research/catalog-scope-audit.json
cd ../scraper
node oddspedia/historicalCli.js
```

O coletor termina um campeonato antes de iniciar o seguinte. Descobre as
temporadas na própria fonte, pagina o calendário e inclui apenas status 8
(encerrado), respeitando a data atual. Verifica o identificador interno e
a temporada de cada página, preservando `?m=` para confrontos recorrentes.

Consulta os mercados anunciados pela fonte, todas as casas e linhas retornadas
pela comparação, todos os períodos e todas as seleções, incluindo mercados com
mais de três resultados. Nos mercados de jogadores, consulta também a
comparação por jogador, incluindo suas linhas alternativas. Usa o contexto
geográfico normal da página, sem substituí-lo pelo padrão BR do coletor antigo.

## Acompanhamento e retomada

Os arquivos ficam em `.collector/historical-odds/`, fora do Git:

- `progress.json`: estado, PID, campeonato, temporada e progresso.
- `<tournament_id>/fixtures.json`: calendário descoberto das edições escolhidas.
- `<tournament_id>/matches/<source_id>/`: identidade e cotações comprimidas,
  separadas por mercado e por jogador, com checkpoints.
- `collector.lock`: impede dois processos sobre o mesmo conjunto de dados.

Rodar o comando novamente reaproveita os checkpoints. Corrupção de arquivo é
tratada como erro, não como coleta concluída. A verificação do navegador e
respostas 403/429 interrompem a execução. O usuário precisa resolver o acesso
normalmente e reiniciar o comando. Se o processo foi encerrado à força, confirme
que o PID do lock não está mais executando antes de remover somente esse lock.

## Limites e etapas pendentes

As cotações são snapshots históricos de mercados pré-jogo (`inplay=0`). Não
são rotuladas como fechamento certificado. A cobertura refere-se às ofertas
que a Oddspedia retorna na sessão atual, não a uma garantia de que todos os
preços já publicados continuam disponíveis. Movimentações ao longo do tempo
não fazem parte desta etapa, e seu manifesto as marca como não coletadas.

Esta implementação é a etapa de coleta. **Não treina nem modifica o motor e
não apaga odds.** Seu estado final é `collected_pending_training`.

Antes de alimentar o motor, é necessário conferir os vínculos de partidas e
jogadores, resultados de tempo regulamentar, partidas administrativamente
alteradas e mercados com devolução/meia liquidação; remover a margem apenas
de conjuntos de resultados compatíveis da mesma casa/oferta; e separar treino
e validação em ordem temporal. O motor atual não prevê todos os mercados
individuais da fonte, portanto coletar esses dados não implica já aproveitá-los.

A remoção dos dados brutos depende de persistência e validação dos parâmetros
aprendidos. Os parâmetros e métricas agregadas devem sobreviver sem acesso às
odds originais. Nenhuma limpeza automática está implementada nesta etapa.
