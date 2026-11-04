# Premier League 2026/27

O único escopo autorizado é Inglaterra → Premier League → 2026/27
(Sofascore 17/96668). A configuração CATALOG_ALLOWED_SEASONS bloqueia outras
competições e temporadas na fila, no transporte HTML e na projeção do catálogo.
Referências encontradas em perfis nunca ampliam o escopo.

## Fontes e cobertura

- Calendário: 380 jogos do PDF oficial, com as circulares de alteração publicadas
  em https://www.premierleague.com/en/media/publications. O manifesto inicial
  versionado está em data/premier-league/2026-27/fixtures.json. Horários ainda
  não confirmados são indicados na tela; não são tratados como horários oficiais.
- Regulamento: handbook oficial 2026/27, seção C. Vitória vale 3 pontos;
  empate, 1. Desempates: saldo e gols marcados; igualdade integral compartilha
  posição. C.17 só se aplica após a conclusão e quando uma decisão é necessária:
  pontos nos confrontos diretos, gols fora nesses confrontos e eventual jogo
  extra. Os três últimos são rebaixados. Vagas europeias permanecem provisórias
  enquanto EPS, copas e elegibilidade não estiverem definidos.
- Resultados: arquivo público estático
  https://football-data.co.uk/mmz4281/2627/E0.csv, com placares e métricas
  efetivamente publicadas. Colunas de odds são ignoradas. Cada partida guarda
  a origem e a cobertura em source_coverage.
- Sofascore: o usuário autorizou posteriormente o acesso direto ao JSON com
  curl_cffi. SOFASCORE_JSON_ENABLED=True habilita esse transporte, sempre
  restrito à Premier League 2026/27. O modo HTML continua disponível com False.
  HTTP 403/429 interrompe a consulta sem contornar desafios e preserva os
  últimos dados válidos. A conexão local testada retornou 403; isso não comprova
  o resultado de uma consulta executada dentro do Railway.
- Escudos: arquivos PNG locais de football-logos.cc, com correspondência exata
  ou alias explícito e origem registrada. Apenas os 20 participantes e a liga.

Sem API, escalações, mapas e estatísticas avançadas podem ficar indisponíveis.
Ausência não é um zero observado, nem uma coleta bem-sucedida.

## Teste no servidor e importação pelo navegador

O transporte HTML acompanha até três redirecionamentos HTTP 301/302/303/307/308
para páginas HTTPS do Sofascore com o mesmo tipo e identificador de entidade.
Todos os destinos são validados antes da requisição. O limite total da consulta
é 25 segundos. Um 302 sem Location, um ciclo ou um destino inesperado tem uma
mensagem própria; HTTP 403/429 continua sendo informado como bloqueio real.
Depois de publicar alterações do coletor, atualize também o deploy do worker.

No Shell do serviço Django do Railway, o diagnóstico pode ser executado com:

    /app/.venv/bin/python scripts/probe_tournament_metadata.py

Ele mostra a URL final, o campeonato e as temporadas retornadas, sem gravar
dados no catálogo. Um teste local não verifica a conexão de saída do Railway.

O botão “Testar conexão do backend”, em /admin/sofascore, faz uma única consulta
e informa o host que a executou. É exclusivo de staff, tem intervalo mínimo
de um minuto e não altera dados esportivos. Para verificar a saída de produção,
o painel precisa apontar para o backend de produção com esta versão publicada.
Alternativamente, execute scripts/probe_sofascore_json.py no Shell do serviço
Django. Alguns ambientes usam python3 ou o Python do virtualenv em vez de python.
Abrir o domínio de produção a partir do computador local não testa a saída dele.

O botão “Importar arquivo” aceita pacotes JSON com path/data e arquivos HAR
exportados com o conteúdo das respostas (até 50 MB). No navegador habitual:

1. Abra uma partida da Premier League 2026/27 e abra F12 → Network/Rede.
2. Ative Preserve log, limpe a lista e recarregue a página.
3. Abra Estatísticas e Formações; clique nos jogadores para carregar seus dados.
4. Exporte HAR com conteúdo, preferindo a opção sanitizada, e importe no admin.

Não é necessário colar scripts no console. O importador não faz novas consultas
ao Sofascore. Lê somente corpos de respostas do domínio Sofascore, aceita JSON
em base64, extrai a identidade da partida do HTML quando presente e descarta
cookies/cabeçalhos. Dados de outras temporadas não são gravados no catálogo.
O arquivo também pode ser importado no servidor com:

    python manage.py import_sofascore arquivo.har

## Operação

### Cápsulas ao vivo no cabeçalho

O cabeçalho consulta /api/sofascore/livescores/ a cada 5 segundos enquanto a
página está visível. Mostra apenas escudos, placar e o relógio do período
informado pela fonte, incluindo intervalo e acréscimos. Não calcula o minuto
somente a partir do horário de início. O pulso respeita a preferência de
movimento reduzido do navegador. Partidas de ligas/temporadas não ativas são
filtradas. O último placar conhecido permanece visível, sem avisos na faixa,
até confirmação explícita de encerramento, cancelamento ou adiamento. Se os
dados ficarem antigos, o relógio fica no último minuto confirmado. O navegador
guarda o snapshot para conservá-lo também após recarregar durante uma interrupção.

O worker normal atualiza os placares entre as coletas. Para manter a frequência
de 10 segundos mesmo durante jobs longos, execute um serviço separado no Railway
com o mesmo código e NEON_DATABASE_URL do backend:

    python manage.py run_live_scores_worker

No Windows, instale a inicialização automática para o usuário atual:

    powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/install_live_scores_autostart.ps1

A tarefa `EntreOdds - Placares ao vivo` inicia no login, verifica o supervisor a cada
minuto e não tem limite de execução. O supervisor evita instâncias duplicadas,
reinicia o coletor em até 10 segundos após uma saída e recupera travamentos sem
heartbeat por 3 minutos. Falhas temporárias no banco são registradas e repetidas
sem encerrar o coletor. Se o Agendador não permitir a instalação, o instalador usa
a inicialização do usuário no Windows. Logs e PIDs ficam em `.collector/live-supervisor.*`
e `.collector/live-worker-AAAA-MM-DD.log`. O computador precisa estar ligado,
conectado e com a sessão do usuário ativa; para operação independente dele, mantenha
o serviço `live` em um servidor sempre ativo.

A linha live do Procfile documenta esse processo; configure o serviço no Railway.
No modo online, a leitura dos placares também agenda confirmações individuais
em segundo plano, sem aguardar estatísticas ou a fila de coletas. A tentativa é
limitada entre os processos web pelo Neon; cada rodada consulta até quatro
partidas, alternando as pendentes para que uma falha não bloqueie as demais.
Um encerramento já confirmado no cache ou no catálogo prevalece sobre uma
cópia antiga da lista ao vivo. Não se declara o fim apenas pelo tempo decorrido.
Com SOFASCORE_OFFLINE=True, visitantes leem apenas os dados já gravados no Neon.
Um HTTP 403/429 da fonte é registrado em live:attempt, sem criar dados simulados.
O indicador não garante acesso à fonte se o Sofascore bloquear a conexão do servidor.

A faixa desliza em sequência somente se o conteúdo ultrapassar a largura
disponível; redimensionamentos e novos jogos recalculam isso. Pausa com mouse
e foco de teclado; movimento reduzido usa rolagem manual. Falhas HTTP não
removem as cápsulas já conhecidas, e respostas sem determinado jogo iniciam
a confirmação individual em vez de apagá-lo imediatamente.

No monitor dedicado, placares e confirmação individual têm ciclos de 10s,
independentes da thread de detalhes e previsões. A atualização rápida grava
o snapshot e enfileira jogos que saíram
do ao vivo para finalização. O processamento pesado não segura o próximo ciclo
do placar. A fila de finalização usa bloqueio transacional para não perder
novos jogos enquanto outro ciclo conclui os anteriores.

### Página da partida ao vivo

Lista de partidas, detalhe e classificação consultam o mesmo snapshot do
placar ao vivo no Neon. Cabeçalhos mais recentes substituem status e placar
de registros antigos, mesmo antes da projeção completa no catálogo. As telas
consultam a cada 5 segundos durante os jogos, preservando abas e filtros.

A classificação exibe um sinal ao vivo e o placar junto dos dois times.
Vitórias provisórias ficam verdes, derrotas vermelhas e empates âmbar; pontos,
GP, GC e SG usam a mesma cor do resultado. Os totais são uma projeção de leitura
sobre os jogos encerrados, sem gravar resultados parciais como definitivos.
Se a tabela da fonte já inclui o jogo em andamento, o baseline é recomposto
para não somar novamente. Grupos/fases são calculados separadamente. O fim
confirmado remove o sinal e mantém os totais finais recebidos no catálogo.

O mesmo worker renova estatísticas e eventos a cada ciclo de 30 segundos e
escalações/estatísticas individuais a cada 60 segundos. A página consulta o
Neon a cada 5 segundos, preservando a aba selecionada e os cards abertos.
Depois do apito final, o worker tenta novamente os detalhes que falharam;
a página continua consultando a cada 60 segundos para receber correções.
Os intervalos são alvos: latência e bloqueios da fonte podem atrasá-los.

A previsão ao vivo usa o histórico anterior da mesma competição/temporada,
o placar atual, o tempo restante estimado e xG ao vivo quando disponível.
O modelo calcula gols adicionais e condiciona os mercados ao placar atual.
Mercados de primeiro gol, períodos e contagens sem modelo ao vivo são omitidos.
Sem histórico mínimo ou relógio válido, a previsão fica indisponível. O modelo
não cobre prorrogação/disputa de pênaltis. Uma falha preserva os últimos dados
e informa a desatualização; não cria estatísticas ausentes na fonte.

### Banco único no Neon

O site, o admin e os workers usam o mesmo Neon por NEON_DATABASE_URL. Defina
essa variável nos serviços web e worker do Railway com a mesma conexão usada
na coleta local. Ela tem prioridade sobre o Postgres que o Railway injeta em
DATABASE_URL. O fallback DATABASE_URL só é aceito quando também aponta ao Neon.
SQLite fica restrito aos testes isolados. A conexão nunca vai para o frontend.

O deploy aplica migrations e disponibiliza os arquivos dos 21 escudos incluídos
em data/catalog-images. Não importa snapshots nem sobrescreve registros do Neon.
Contas, conteúdo editorial e dados esportivos também vêm do mesmo banco Neon.
Os dados do Postgres antigo do Railway não são apagados nem migrados por essa troca.

Verifique a conexão no Shell do backend depois de configurar a variável e publicar:

    /app/.venv/bin/python manage.py verify_neon_database

O comando informa o provedor e os totais, sem imprimir a conexão ou credenciais.
O painel /admin/sofascore também informa o provedor em “Banco de dados”.

O catálogo fica no Neon configurado em NEON_DATABASE_URL. ApiCache preserva
os recursos permitidos; as telas leem as tabelas catalog e o cache local.
O admin do frontend oferece /admin/catalogo (cadastros, elencos, vínculos,
regras e escudos), /admin/partidas (partidas, eventos, estatísticas e escalação)
e /admin/sofascore (intervalo, fila e cobertura). As mesmas entidades aparecem
em Catálogo Esportivo no Django Admin.

Após instalar requirements e aplicar migrations, configure um serviço worker
separado no servidor, com o mesmo código e NEON_DATABASE_URL do backend:

    python manage.py run_sofascore_worker

Alternativa por cron:

    python manage.py run_sofascore_worker --once

O Procfile documenta o processo; não cria um serviço Railway automaticamente.
A coleta automática da liga precisa estar habilitada no admin. O intervalo
padrão é 15 minutos. A cada coleta, atualiza os resultados do CSV; diariamente,
consulta novas circulares oficiais e elencos. Perfis já coletados são
reaproveitados por sete dias. O tempo de publicação dos resultados depende da
fonte; não há garantia de atualização imediata ao apito final. Recursos de jogos
encerrados encontrados no HTML são revistos após 24 horas.

Atualização manual exclusivamente desta temporada:

    python manage.py refresh_premier_league

Dados operacionais/PDFs ficam em .collector/, fora do Git. O calendário inicial
versionado permite reconstruí-los no servidor. Arquivos enviados e escudos em
MEDIA_ROOT precisam de armazenamento persistente em produção.

Mantenha SOFASCORE_OFFLINE=True no serviço web para as visitas lerem só o banco.
Dados não publicados ou falhas de rede preservam os últimos dados válidos.
Um CSV incompleto não transforma partidas encerradas em futuras.

## Verificação

### Probabilidades da classificação

A opção Probabilidades da tabela de pontos corridos consulta
`/api/sofascore/leagues/<slug>/season-probabilities/`. Ela substitui os totais
por chances de título e das zonas da temporada. Regras cadastradas no admin
têm prioridade; na ausência delas, usa as faixas do snapshot de classificação.
Acesso direto e participação em playoffs são eventos separados. Copas externas
e vagas condicionais não são simuladas como se estivessem garantidas.

São 3.000 simulações Gamma-Poisson aproximadas com gols marcados/sofridos,
mando observado na liga e ajuste dos adversários enfrentados. As exposições
de ataque/defesa são estimadas por 16 iterações regularizadas, com prior
equivalente a seis jogos médios. Cada temporada sorteia forças de ataque e
defesa, mantidas durante seus jogos restantes: incerteza sobre a força não
desaparece por simular muitos jogos. As taxas de gols ficam entre 0,15 e 5.
Não há reputação do time nem dados de temporadas não selecionadas. Este é um
modelo experimental, sem calibração histórica de probabilidades de temporada;
a interface informa isso e mostra o tamanho da amostra. Resultados conhecidos,
pontos e ajustes são preservados. A metodologia vale para todos os campeonatos.
Cada jogo restante soma 3/0 pontos em vitória/derrota ou 1/1 em empate.
Os pontos atuais são o ponto de partida de todos os cenários. Para cada time,
o limite é pontos atuais + 3 × seus confrontos restantes, incluindo atrasados.
Esses limites individuais não são simultaneamente atingíveis: os confrontos
são compartilhados. A tabela mostra jogos/pontos a disputar e pontuação máxima.
Turno e returno recompõe os pares ainda não disputados; turno único exige
calendário completo para conhecer o mando. O histórico de jogos precisa
coincidir com jogos, vitórias e gols da classificação. Sem essa consistência,
o endpoint explica a indisponibilidade. Não consulta o Sofascore durante o cálculo.

O formato da temporada sobrescreve o da competição. Em Admin > Catálogo >
Competições configure turnos, participantes e ordem de desempate; em Regras
configure as zonas por temporada. Há perfis por edição para as cinco ligas
já carregadas, documentados em `season_forecast.py`, com referências oficiais.
Critérios sem modelo (cartões futuros, sorteio e jogo extra) deixam a chance
compartilhada entre os empatados; essa limitação aparece na metodologia.
O cache é invalidado pelo conteúdo da classificação, jogos, formato ou regras
e dura até cinco minutos para entradas idênticas. A tela consulta novamente a cada cinco segundos.
Durante jogos ao vivo, o placar atual é fixado em cada simulação e apenas os
gols do tempo restante são sorteados. O tempo confirmado pela fonte é agrupado
em intervalos de 15 segundos; um gol ou correção de placar invalida o cálculo
imediatamente. A mesma semente da temporada é usada entre mudanças de placar,
reduzindo oscilações causadas apenas por sorteios diferentes.
A base usa os jogos encerrados do catálogo, preservando ajustes de pontos.
Uma tabela que já inclui o jogo ao vivo é normalizada para não somá-lo duas
vezes; um apito final já confirmado pode ser usado antes da próxima tabela da
fonte. Histórico realmente incompleto continua impedindo a projeção.

0%/100% exigem prova independente das simulações: limites conservadores de
pontos, vitórias e posições finais. O tooltip informa os limites usados;
se um empate ainda puder mudar a situação, não se declara certeza.
As demais probabilidades próximas dos extremos continuam como <0,1%/>99,9%.

Os workers `run_live_scores_worker` e `run_sofascore_worker` detectam cada
novo resultado encerrado, gols e tempo dos jogos ao vivo, correção de placar, reabertura/remoção de resultado
e ajuste de pontos. Atualizam a classificação, se necessário, e recalculam
a projeção sem depender de uma visita. O resultado fica compartilhado no
Neon em `season-forecast:v4:<torneio>:<temporada>`. A versão do modelo participa
da chave de conteúdo e da revisão do worker, evitando reaproveitar estimativas
da versão anterior. Uma falha da fonte mantém
a tarefa pendente em `forecast-job:<torneio>:<temporada>`, com nova tentativa
após 60 segundos. A detecção acompanha os ciclos do worker e a disponibilidade
do resultado na fonte; a página aberta consulta novamente a cada cinco segundos.

    python manage.py test apps.catalog apps.sofascore --settings=config.test_settings --noinput
    python manage.py check --settings=config.test_settings

Os testes usam SQLite em memória e não alteram o banco do .env.
