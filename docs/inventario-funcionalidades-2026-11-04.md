# Inventário de funcionalidades — EntreOdds

Nova implementação local: [Liga gratuita e Estúdio Premium](liga-premium-2026-11-04.md), incluindo recursos, regras, limites da verificação jurídica e publicação no Railway.

Revisão de 4 de novembro de 2026. Escopo: rotas e componentes do frontend, chamadas à API, rotas e serviços do backend, administração e processos de coleta do código local.

Atualização após a decisão do proprietário: recursos de apostas, bolões e economia virtual foram desativados, mantendo sua implementação e seus dados. A lista abaixo registra o levantamento original. Consulte o [registro da desativação e das configurações de reativação](recursos-desativados.md) para o estado atual desses módulos.

Este é um inventário de implementação, não uma certificação de funcionamento em produção. Não foi necessário acessar contas de usuários, o banco Neon ou pagamentos. Alterações locais ainda não publicadas também fazem parte deste levantamento. A cobertura de uma tela esportiva depende dos dados efetivamente coletados.

Use os identificadores para registrar decisões como **manter**, **remover**, **ajustar** ou **avaliar depois**. A planilha CSV ao lado tem a mesma lista e uma coluna de decisão vazia. Nenhuma funcionalidade foi removida ou alterada durante este levantamento.

**Como interpretar a situação**

| Situação                       | Significado                                                                              |
| ------------------------------ | ---------------------------------------------------------------------------------------- |
| Tela                           | Interface encontrada na navegação atual.                                                 |
| Tela + API / Tela + dados      | Interface e ligação com o backend encontradas. Não significa teste completo em produção. |
| Tela + servidor                | Interface vinculada a serviços ou processos de atualização.                              |
| Admin + API / Admin + servidor | Função acessível no painel administrativo React e implementada no backend.               |
| Servidor                       | Lógica em serviço, worker ou comando, sem necessidade de tela própria.                   |
| Backend / Somente backend      | Estrutura, API ou operação administrativa sem tela atual correspondente no frontend.     |
| Django Admin                   | Administração nativa do backend, distinta do painel React.                               |
| Fora da navegação              | Arquivo ou componente existente, sem ligação às páginas atuais.                          |
| Parcial                        | Interface presente, mas com uma limitação específica identificada.                       |

**Pontos que influenciam a escolha**

- O cadastro de campeonatos não se limita mais à Premier League. As seleções do admin definem o escopo. O README da raiz ainda contém descrições antigas sobre exclusividade da Premier League e ausência de acesso a JSON.
- Probabilidades estatísticas de futebol e o módulo antigo de cotações de casas de apostas são recursos distintos. A página atual de Probabilidades usa o motor próprio.
- Minhas Ferramentas contém artigos salvos. As calculadoras antigas, diário e simulações de apostas continuam nas APIs, sem tela correspondente nessa página.
- O simulador manual de tabela e a linha do tempo alternativa estão no código, mas não estão acessíveis na página atual de campeonatos.
- A Liga da comunidade é uma competição entre usuários, não o cadastro de ligas de futebol. Sua geografia e seus bots pertencem a esse módulo.
- Resolver palpites públicos e mercados de bolões tem implementação administrativa. Não foi encontrada uma ligação automática desses serviços com o apito final dos jogos reais.
- A API de notificações existe. Não foi encontrada uma central de notificações ou sino conectado ao site atual.
- Gráficos de momentum, mapas de finalizações e posições médias não têm uma visualização própria conectada à página atual da partida. Há recursos de coleta e preservação de dados além do que as telas mostram. O mapa de calor individual tem visualização no card do jogador.
- Recuperação de senha por email, login social, aplicativo móvel, notificações push e integração ativa com Oddspedia não foram encontrados nas rotas e fluxos atuais. Eles não foram contados como funcionalidades implementadas.

**Dependências para decidir o que retirar**

| Recurso                             | Dependências principais                                                                        |
| ----------------------------------- | ---------------------------------------------------------------------------------------------- |
| Estatísticas e perfis esportivos    | Catálogo, dados coletados, campeonatos e temporadas selecionados.                              |
| Jogos ao vivo                       | Catálogo, cache compartilhado, acesso à fonte e processos de confirmação.                      |
| Probabilidades das partidas         | Histórico esportivo e motor de previsão.                                                       |
| Probabilidades do campeonato        | Histórico encerrado suficiente, formato, regras, participantes e placares ao vivo disponíveis. |
| Palpites públicos                   | Conta, partida, previsão e resolução de resultados.                                            |
| Ranking, reputação, XP e conquistas | Conta e eventos dos palpites públicos.                                                         |
| Liga entre usuários                 | Conta, geografia, grupos, temporadas e palpites públicos resolvidos.                           |
| Bolões                              | Conta, catálogo esportivo, previsões, fichas e resolução dos resultados.                       |
| Tackle                              | Carteiras, transações, loja e recompensas dos módulos mantidos.                                |
| Loja e Premium                      | Conta, catálogo de produtos ou planos e configuração de cobrança quando houver pagamento real. |
| Comentários, seguidores e feed      | Contas e módulo social.                                                                        |
| Artigos salvos                      | Conta e conteúdo editorial.                                                                    |

**Arquivos usados para conferir o inventário**

| Área                     | Pontos de entrada no código                                                                                                                                                                                            |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Rotas e navegação        | [App.tsx](../frontend-eo/src/App.tsx), [AdminLayout.tsx](../frontend-eo/src/layouts/AdminLayout.tsx), [Navbar.tsx](../frontend-eo/src/components/layout/Navbar.tsx).                                                   |
| Conteúdo editorial       | [ArticleView.tsx](../frontend-eo/src/components/articles/ArticleView.tsx), [AdminArticleForm.tsx](../frontend-eo/src/pages/admin/AdminArticleForm.tsx), [content/views.py](../backend-eo/apps/content/views.py).       |
| Campeonatos e chaves     | [Estatisticas.tsx](../frontend-eo/src/pages/Estatisticas.tsx), [KnockoutBracket.tsx](../frontend-eo/src/components/stats/KnockoutBracket.tsx).                                                                         |
| Perfis esportivos        | [EntityProfile.tsx](../frontend-eo/src/components/stats/EntityProfile.tsx), [catalog/profiles.py](../backend-eo/apps/catalog/profiles.py).                                                                             |
| Partidas                 | [MatchPage.tsx](../frontend-eo/src/pages/MatchPage.tsx), [PlayerMatchCard.tsx](../frontend-eo/src/components/match/PlayerMatchCard.tsx).                                                                               |
| Probabilidades           | [predictions/engine.py](../backend-eo/apps/predictions/engine.py), [predictions/inplay.py](../backend-eo/apps/predictions/inplay.py), [sofascore/season_forecast.py](../backend-eo/apps/sofascore/season_forecast.py). |
| Atualização ao vivo      | [sofascore/live.py](../backend-eo/apps/sofascore/live.py), [live_overlay.py](../backend-eo/apps/sofascore/live_overlay.py), [useLiveMatches.ts](../frontend-eo/src/hooks/useLiveMatches.ts).                           |
| Coleta e controle        | [AdminSofascore.tsx](../frontend-eo/src/pages/admin/AdminSofascore.tsx), [sofascore/views.py](../backend-eo/apps/sofascore/views.py), [sync.py](../backend-eo/apps/sofascore/sync.py).                                 |
| Contas e perfis          | [Settings.tsx](../frontend-eo/src/pages/Settings.tsx), [Profile.tsx](../frontend-eo/src/pages/Profile.tsx), [accounts/views.py](../backend-eo/apps/accounts/views.py).                                                 |
| Social e palpites        | [social/views.py](../backend-eo/apps/social/views.py), [social/services.py](../backend-eo/apps/social/services.py), [calculators/services.py](../backend-eo/apps/calculators/services.py).                             |
| Bolões e Liga            | [boloes/views.py](../backend-eo/apps/boloes/views.py), [liga/views.py](../backend-eo/apps/liga/views.py), [Comunidade.tsx](../frontend-eo/src/pages/Comunidade.tsx).                                                   |
| Loja e cobrança          | [Loja.tsx](../frontend-eo/src/pages/Loja.tsx), [Premium.tsx](../frontend-eo/src/pages/Premium.tsx), [billing/stripe_service.py](../backend-eo/apps/billing/stripe_service.py).                                         |
| Catálogo administrativo  | [AdminCatalog.tsx](../frontend-eo/src/pages/admin/AdminCatalog.tsx), [RegrasTab.tsx](../frontend-eo/src/pages/admin/catalog/RegrasTab.tsx).                                                                            |
| Análises administrativas | [AdminAnalytics.tsx](../frontend-eo/src/pages/admin/AdminAnalytics.tsx), [analytics/views.py](../backend-eo/apps/analytics/views.py).                                                                                  |
| Recursos remanescentes   | [odds/urls.py](../backend-eo/apps/odds/urls.py), [calculators/urls.py](../backend-eo/apps/calculators/urls.py), [CompetitionSimulator.tsx](../frontend-eo/src/components/stats/CompetitionSimulator.tsx).              |

**Lista completa para decisão**

Total: 175 itens em 18 áreas.

**Navegação**

| ID    | Funcionalidade                                               | Onde                         | Situação   | Observação                                                | Decisão |
| ----- | ------------------------------------------------------------ | ---------------------------- | ---------- | --------------------------------------------------------- | ------- |
| NAV01 | Página inicial com destaques editoriais e seções de artigos  | /                            | Tela + API | Depende de artigos publicados                             |         |
| NAV02 | Menu de Notícias Análises Estatísticas e Probabilidades      | Cabeçalho                    | Tela       | Quatro seções principais                                  |         |
| NAV03 | Busca de artigos com atalho Ctrl K                           | Busca do cabeçalho           | Tela + API | A busca atual não é uma busca global de times e jogadores |         |
| NAV04 | Tema claro e escuro                                          | Menu superior                | Tela       | Preferência persistida no navegador                       |         |
| NAV05 | Layout adaptado a celular e menu móvel                       | Site público e admin         | Tela       | Tabelas largas podem ter rolagem horizontal               |         |
| NAV06 | Data relógio e título da seção no cabeçalho                  | Cabeçalho                    | Tela       | Local do cabeçalho fixado como Curitiba                   |         |
| NAV07 | Menu da conta e links para áreas pessoais                    | Menu do usuário              | Tela       | Depende de login                                          |         |
| NAV08 | Rodapé páginas explicativas e página de endereço inexistente | Rodapé e rota não encontrada | Tela       | Inclui Regulamento e Reputação                            |         |

**Editorial**

| ID   | Funcionalidade                                            | Onde                                                     | Situação    | Observação                                                 | Decisão |
| ---- | --------------------------------------------------------- | -------------------------------------------------------- | ----------- | ---------------------------------------------------------- | ------- |
| ED01 | Listagem de notícias                                      | /noticias                                                | Tela + API  | Conteúdo cadastrado pela equipe                            |         |
| ED02 | Listagem de análises                                      | /analises                                                | Tela + API  | Conteúdo cadastrado pela equipe                            |         |
| ED03 | Página completa de artigo                                 | /artigo/:slug e /football/:categoria/:campeonato/:numero | Tela + API  | Título subtítulo conteúdo autor e data                     |         |
| ED04 | Tags e associação de artigo a campeonato e times          | Listagens e artigos                                      | Tela + API  | Metadados editoriais                                       |         |
| ED05 | Artigos em destaque na página inicial                     | /                                                        | Tela + API  | Campo de destaque no cadastro                              |         |
| ED06 | Blocos de métricas projeção forma recente e notas táticas | Página do artigo                                         | Tela + API  | Preenchimento editorial estruturado não geração automática |         |
| ED07 | Indicador de confiança da análise                         | Página do artigo                                         | Tela + API  | Percentual informado no artigo                             |         |
| ED08 | Salvar e remover artigos da coleção pessoal               | Artigos /ferramentas e /configuracoes                    | Tela + API  | Depende de login                                           |         |
| ED09 | Comentários e respostas em artigos                        | Página do artigo                                         | Tela + API  | Depende de login para escrever                             |         |
| ED10 | Cadastro de autores com biografia                         | Admin de conteúdo                                        | Admin + API | Autores vinculáveis aos artigos                            |         |

**Campeonatos**

| ID    | Funcionalidade                                                  | Onde                         | Situação          | Observação                                                                  | Decisão |
| ----- | --------------------------------------------------------------- | ---------------------------- | ----------------- | --------------------------------------------------------------------------- | ------- |
| CAM01 | Catálogo de campeonatos agrupado por país                       | /estatisticas                | Tela + API        | Somente ligas e temporadas selecionadas no admin                            |         |
| CAM02 | Seleção e navegação entre temporadas                            | /estatisticas/:competitionId | Tela + API        | Depende de temporadas cadastradas                                           |         |
| CAM03 | Tabela de classificação com J V E D GP GC SG e pontos           | Aba Classificação            | Tela + API        | Regras e ajustes por edição                                                 |         |
| CAM04 | Zonas coloridas de classificação acesso rebaixamento e playoffs | Tabela e legenda             | Tela + API        | Cores diretas e indiretas diferenciadas                                     |         |
| CAM05 | Classificação por grupos e por fases                            | Aba da fase                  | Tela + API        | Depende do formato e dos dados do campeonato                                |         |
| CAM06 | Lista de jogos por rodada fase e ordem cronológica              | Aba Partidas                 | Tela + API        | Mostra resultados e horários de jogos futuros                               |         |
| CAM07 | Artilharia                                                      | Aba Artilheiros              | Tela + API        | Depende da cobertura coletada                                               |         |
| CAM08 | Chaveamento horizontal de mata-mata com navegação por fase      | Aba Chave                    | Tela + API        | Fases anteriores colapsam e final integra a árvore                          |         |
| CAM09 | Placares de ida volta agregado e pênaltis                       | Chaveamento                  | Tela + API        | Cartões mantêm dimensões e espaço para pênaltis                             |         |
| CAM10 | Playoffs separados do mata-mata principal                       | Aba Playoffs                 | Tela + API        | Inclui variantes de acesso e rebaixamento                                   |         |
| CAM11 | Cartão de classificação direta para a fase seguinte             | Chaveamento                  | Tela + API        | Exige confirmação do avanço na chave para não confundir adversário pendente |         |
| CAM12 | Simulador manual de resultados e classificação                  | CompetitionSimulator.tsx     | Fora da navegação | Componente existe mas não é utilizado pelas páginas atuais                  |         |
| CAM13 | Linha do tempo alternativa de rodadas                           | CompetitionTimeline.tsx      | Fora da navegação | Componente existe sem ligação à página atual                                |         |

**Ao vivo**

| ID     | Funcionalidade                                                     | Onde                    | Situação          | Observação                                                                    | Decisão |
| ------ | ------------------------------------------------------------------ | ----------------------- | ----------------- | ----------------------------------------------------------------------------- | ------- |
| LIVE01 | Faixa de jogos ao vivo entre a data e o relógio                    | Cabeçalho               | Tela + servidor   | Escudos placar minuto e pulso visual                                          |         |
| LIVE02 | Rolagem contínua apenas quando os jogos não cabem                  | Cabeçalho               | Tela              | Pausa com foco ou mouse e respeita movimento reduzido                         |         |
| LIVE03 | Clique no jogo ao vivo abre a partida                              | Cabeçalho               | Tela              | Ligação com a página da partida                                               |         |
| LIVE04 | Atualização de placar e status na lista de jogos e na partida      | Partidas e detalhes     | Tela + servidor   | Consultas periódicas de cinco segundos no frontend                            |         |
| LIVE05 | Indicador de time jogando na classificação                         | Tabela de classificação | Tela + servidor   | Placar orientado pela perspectiva do time da linha                            |         |
| LIVE06 | Tabela provisória com pontos e resultados durante o jogo           | Tabela de classificação | Tela + servidor   | Evita somar a partida duas vezes                                              |         |
| LIVE07 | Destaque pulsante em V E D e pontos                                | Tabela de classificação | Tela              | Vitória verde empate azul derrota vermelha sem destaque ao vivo em GP GC e SG |         |
| LIVE08 | Preservação do último placar em falha de atualização               | Cabeçalho               | Tela + servidor   | Não encerra um jogo apenas pelo tempo decorrido                               |         |
| LIVE09 | Confirmação individual de encerramento e consolidação do resultado | Backend e workers       | Servidor          | Depende de acesso à fonte e processos ativos                                  |         |
| LIVE10 | Seção alternativa de jogos ao vivo na página inicial               | LiveGamesSection.tsx    | Fora da navegação | O componente separado não é utilizado pela Home atual                         |         |

**Partidas**

| ID    | Funcionalidade                                                    | Onde                | Situação   | Observação                                                          | Decisão |
| ----- | ----------------------------------------------------------------- | ------------------- | ---------- | ------------------------------------------------------------------- | ------- |
| PAR01 | Cabeçalho com times escudos resultado data rodada e status        | /partidas/:matchId  | Tela + API | Horário de Brasília para partidas futuras                           |         |
| PAR02 | Estádio árbitro e informações da partida                          | Página da partida   | Tela + API | Depende dos dados coletados                                         |         |
| PAR03 | Estatísticas completas agrupadas por tipo                         | Aba Estatísticas    | Tela + API | Mostra as métricas disponíveis em vez de limitar a sete indicadores |         |
| PAR04 | Filtro de estatísticas por jogo completo primeiro e segundo tempo | Aba Estatísticas    | Tela + API | Períodos dependem da cobertura da fonte                             |         |
| PAR05 | Escalação com titulares reservas capitão formação e notas         | Aba Escalações      | Tela + API | Apresentação atual em listas dos dois times                         |         |
| PAR06 | Card de desempenho do jogador naquela partida                     | Clique na escalação | Tela + API | Métricas individuais nota e link ao perfil                          |         |
| PAR07 | Mapa de calor do jogador                                          | Card do jogador     | Tela + API | Só aparece quando os pontos foram coletados                         |         |
| PAR08 | Linha de eventos com gols cartões e substituições                 | Aba Eventos         | Tela + API | Depende da cobertura da fonte                                       |         |
| PAR09 | Histórico de confrontos entre os times                            | Aba Histórico       | Tela + API | Restrito ao histórico disponível no catálogo                        |         |
| PAR10 | Previsões estatísticas e palpites públicos                        | Aba Previsões       | Tela + API | Palpites só podem ser registrados antes do jogo                     |         |

**Perfis esportivos**

| ID    | Funcionalidade                                    | Onde                   | Situação   | Observação                                                   | Decisão |
| ----- | ------------------------------------------------- | ---------------------- | ---------- | ------------------------------------------------------------ | ------- |
| PER01 | Página própria de time                            | /times/:teamId         | Tela + API | Escudo país estádio e dados disponíveis                      |         |
| PER02 | Página própria de jogador                         | /jogadores/:playerId   | Tela + API | Foto posição camisa nacionalidade e clube quando disponíveis |         |
| PER03 | Página própria de árbitro                         | /arbitros/:refereeName | Tela + API | Partidas e métricas agregadas disponíveis                    |         |
| PER04 | Filtros por campeonato e temporada                | Perfis esportivos      | Tela + API | Respeita o recorte selecionado                               |         |
| PER05 | Alternância entre totais e médias por jogo        | Perfis esportivos      | Tela + API | Notas e percentuais não são somados                          |         |
| PER06 | Busca de métricas e tamanho da amostra            | Perfis esportivos      | Tela + API | Indica quantos jogos têm a estatística                       |         |
| PER07 | Lista de partidas do time jogador ou árbitro      | Perfis esportivos      | Tela + API | Links para os detalhes                                       |         |
| PER08 | Elenco e acesso aos jogadores pelo perfil do time | Perfil do time         | Tela + API | Depende dos vínculos coletados                               |         |
| PER09 | Endereços legíveis para times e jogadores         | Perfis esportivos      | Tela + API | Identificadores antigos continuam aceitos                    |         |

**Probabilidades**

| ID    | Funcionalidade                                                        | Onde                           | Situação        | Observação                                                                                  | Decisão |
| ----- | --------------------------------------------------------------------- | ------------------------------ | --------------- | ------------------------------------------------------------------------------------------- | ------- |
| PRO01 | Painel das próximas partidas por campeonato                           | /probabilidades                | Tela + API      | Lista atual limitada a doze partidas futuras por seleção                                    |         |
| PRO02 | Probabilidades de vitória empate e derrota                            | Lista e página da partida      | Tela + API      | Modelo estatístico próprio                                                                  |         |
| PRO03 | Gols esperados e força ofensiva e defensiva                           | Aba Previsões                  | Tela + API      | Base na temporada e competição disponíveis                                                  |         |
| PRO04 | Grupos de previsões de gols e resultados                              | Aba Previsões                  | Tela + API      | Inclui dupla chance empate anula ambos marcam placares exatos totais handicap e combinações |         |
| PRO05 | Previsões de tempos escanteios cartões chutes defesas faltas e passes | Previsões antes do jogo        | Tela + API      | Dependem das médias de entrada disponíveis                                                  |         |
| PRO06 | Probabilidades da partida condicionadas ao placar e tempo restante    | Previsões ao vivo              | Tela + servidor | Considera xG ao vivo quando disponível e restringe os tipos de previsão ao modelo suportado |         |
| PRO07 | Probabilidades de título copas acesso playoffs e rebaixamento         | Classificação > Probabilidades | Tela + servidor | Para campeonatos de pontos corridos com formato e histórico suficientes                     |         |
| PRO08 | Simulações do campeonato condicionadas aos jogos ao vivo              | Classificação > Probabilidades | Tela + servidor | Fixa gols já marcados e simula apenas o restante de cada partida                            |         |
| PRO09 | Jogos e pontos ainda disputáveis e teto de pontuação por time         | Tabela de probabilidades       | Tela + API      | Limites consideram partidas que ainda não terminaram                                        |         |
| PRO10 | Exibição de 0% e 100% somente com prova matemática                    | Tabela de probabilidades       | Tela + API      | Extremos sem prova aparecem como menor que 0,1% ou maior que 99,9%                          |         |
| PRO11 | Explicação do método amostra e regulamento                            | Tabela de probabilidades       | Tela + API      | Projeções são experimentais e não têm calibração histórica comprovada                       |         |

**Conta**

| ID    | Funcionalidade                                         | Onde                          | Situação   | Observação                                             | Decisão |
| ----- | ------------------------------------------------------ | ----------------------------- | ---------- | ------------------------------------------------------ | ------- |
| CON01 | Cadastro login saída e renovação de sessão             | /cadastro e /entrar           | Tela + API | Autenticação por email e senha                         |         |
| CON02 | Cadastro por convite e validação de código             | /convite/:code                | Tela + API | Pode depender da configuração de cadastro por convite  |         |
| CON03 | Editar nome biografia avatar e banner                  | /configuracoes                | Tela + API | Upload de imagem disponível                            |         |
| CON04 | Alterar senha autenticado                              | /configuracoes                | Tela + API | Não equivale a recuperação de senha por email          |         |
| CON05 | Configurar visibilidade do perfil público              | /configuracoes                | Tela + API | Opções de privacidade do perfil                        |         |
| CON06 | Perfil público com estatísticas e gráficos de palpites | /perfil/:username             | Tela + API | Inclui desempenho por mercado e faixa de probabilidade |         |
| CON07 | Artigos salvos na conta                                | /configuracoes e /ferramentas | Tela + API | São duas entradas para o mesmo recurso                 |         |
| CON08 | Saldo e histórico da moeda virtual Tackle              | /configuracoes                | Tela + API | Carteira interna                                       |         |
| CON09 | Visualizar e cancelar assinatura                       | /configuracoes                | Tela + API | Depende da assinatura e da configuração do Stripe      |         |

**Comunidade**

| ID    | Funcionalidade                                                | Onde                     | Situação        | Observação                                                           | Decisão |
| ----- | ------------------------------------------------------------- | ------------------------ | --------------- | -------------------------------------------------------------------- | ------- |
| SOC01 | Registrar palpite público antes do jogo                       | Aba Previsões da partida | Tela + API      | Sem dinheiro real e com escala de confiança                          |         |
| SOC02 | Histórico e desempenho dos palpites                           | Perfil público           | Tela + API      | Inclui acertos resultados e pontuação em unidades                    |         |
| SOC03 | Resolver palpite como ganho perdido ou anulado                | API administrativa       | Somente backend | Não encontrei liquidação automática ligada ao apito final            |         |
| SOC04 | XP níveis e categorias de reputação                           | Perfil e ranking         | Tela + servidor | Atualizados pelos eventos de palpites                                |         |
| SOC05 | Conquistas e sequências                                       | Perfil público           | Tela + servidor | Dependem dos gatilhos implementados                                  |         |
| SOC06 | Ranking geral semanal mensal por temporada campeonato ou país | /comunidade > Ranking    | Tela + API      | Busca de usuário e filtros                                           |         |
| SOC07 | Seguir e deixar de seguir usuários                            | Perfil e sugestões       | Tela + API      | Rede de seguidores                                                   |         |
| SOC08 | Sugestões de usuários para seguir                             | /feed                    | Tela + API      | Depende de perfis cadastrados                                        |         |
| SOC09 | Feed de atividades e atividade recente do perfil              | /feed e perfil           | Parcial         | O emissor de eventos encontrado cobre principalmente subida de nível |         |
| SOC10 | Notificações e marcação de leitura                            | API social               | Somente backend | Não encontrei central ou sino conectado às telas                     |         |
| SOC11 | Página explicativa de reputação e XP                          | /reputacao               | Tela            | Explica os componentes e categorias                                  |         |

**Bolões**

| ID    | Funcionalidade                                               | Onde                     | Situação    | Observação                                                           | Decisão |
| ----- | ------------------------------------------------------------ | ------------------------ | ----------- | -------------------------------------------------------------------- | ------- |
| BOL01 | Listar bolões e consultar detalhes                           | /comunidade e /bolao/:id | Tela + API  | Salas com fichas virtuais                                            |         |
| BOL02 | Criar bolão com campeonato temporada datas e fichas iniciais | /boloes/criar            | Tela + API  | Restrito a Premium ou administração                                  |         |
| BOL03 | Entrar no bolão e visualizar participantes                   | /bolao/:id               | Tela + API  | Regras de participação aplicadas no backend                          |         |
| BOL04 | Palpitar com fichas nos resultados disponíveis               | Página do bolão          | Tela + API  | Probabilidades oriundas do motor                                     |         |
| BOL05 | Ranking e saldo de fichas por participante                   | Página do bolão          | Tela + API  | Resultados dependem da resolução dos palpites                        |         |
| BOL06 | Importar partidas do catálogo para o bolão                   | Admin e página do bolão  | Admin + API | Operação administrativa                                              |         |
| BOL07 | Resolver mercados anular palpites e finalizar bolão          | Admin e página do bolão  | Admin + API | Não encontrei ligação automática de liquidação ao encerramento real  |         |
| BOL08 | Distribuir prêmios em Tackle ao finalizar                    | Backend do bolão         | Servidor    | Depende da finalização administrativa e das recompensas configuradas |         |

**Liga entre usuários**

| ID    | Funcionalidade                                          | Onde                    | Situação         | Observação                                                           | Decisão |
| ----- | ------------------------------------------------------- | ----------------------- | ---------------- | -------------------------------------------------------------------- | ------- |
| LIG01 | Definir origem geográfica do usuário                    | /comunidade > Liga      | Tela + API       | É uma competição de usuários separada dos campeonatos de futebol     |         |
| LIG02 | Visualizar liga divisão grupo e classificação pessoal   | /comunidade > Liga      | Tela + API       | Depende de grupos formados                                           |         |
| LIG03 | Pirâmide territorial de divisões                        | Admin Liga e backend    | Admin + servidor | Domicílio bairro cidade regional estado e país conforme configuração |         |
| LIG04 | Formação de grupos por temporada                        | Admin Liga              | Admin + API      | Operação administrativa                                              |         |
| LIG05 | Pontuar a Liga a partir de palpites públicos resolvidos | Backend Liga            | Servidor         | Depende do sistema de palpites                                       |         |
| LIG06 | Promoção rebaixamento títulos recordes e histórico      | Admin Liga e backend    | Admin + servidor | Processamento ao fechar a temporada                                  |         |
| LIG07 | Bots para preencher grupos                              | Admin Liga              | Admin + API      | Pode criar e remover bots por origem                                 |         |
| LIG08 | Recompensas por temporada da Liga                       | Backend Liga e economia | Servidor         | Depende de fechamento e configuração                                 |         |

**Loja e economia**

| ID    | Funcionalidade                                  | Onde                  | Situação        | Observação                                      | Decisão |
| ----- | ----------------------------------------------- | --------------------- | --------------- | ----------------------------------------------- | ------- |
| LOJ01 | Catálogo de produtos                            | /loja                 | Tela + API      | Produtos cadastrados no admin                   |         |
| LOJ02 | Compra de produtos com Tackle                   | /loja                 | Tela + API      | Valida saldo estoque e concede acesso           |         |
| LOJ03 | Compra de produtos por cartão via Stripe        | /loja                 | Tela + API      | Exige credenciais preços e webhook configurados |         |
| LOJ04 | Pedidos do próprio usuário                      | /loja > Meus pedidos  | Tela + API      | Histórico e status                              |         |
| LOJ05 | Concessão de acesso ao produto digital comprado | Backend billing       | Servidor        | Depende do tipo de benefício cadastrado         |         |
| LOJ06 | Crédito débito e extrato de Tackle              | Conta admin e backend | Tela + servidor | Compartilhado com recompensas                   |         |

**Premium**

| ID    | Funcionalidade                                      | Onde                     | Situação        | Observação                                   | Decisão |
| ----- | --------------------------------------------------- | ------------------------ | --------------- | -------------------------------------------- | ------- |
| PRE01 | Listagem e comparação de planos                     | /premium                 | Tela + API      | Benefícios e preços vêm do cadastro          |         |
| PRE02 | Checkout de assinatura e acesso Premium             | /premium                 | Tela + API      | Exige configuração do Stripe e seus webhooks |         |
| PRE03 | Renovação cancelamento e expiração de assinatura    | Conta e backend billing  | Tela + servidor | Depende dos eventos do provedor              |         |
| PRE04 | Concessão manual de Premium por prazo ou permanente | Admin Loja > Assinaturas | Admin + API     | Não exige compra do usuário                  |         |

**Admin editorial e catálogo**

| ID    | Funcionalidade                                                             | Onde                                | Situação    | Observação                                      | Decisão |
| ----- | -------------------------------------------------------------------------- | ----------------------------------- | ----------- | ----------------------------------------------- | ------- |
| ADM01 | Painel com contagens de artigos usuários e ligas                           | /admin                              | Admin + API | Acesso administrativo                           |         |
| ADM02 | Criar editar excluir publicar arquivar e destacar artigos                  | /admin/conteudo                     | Admin + API | Inclui rascunho e metadados editoriais          |         |
| ADM03 | Gerenciar autores                                                          | /admin/conteudo                     | Admin + API | Cadastro biografia e status                     |         |
| ADM04 | Gerenciar competições países formatos e imagens                            | /admin/catalogo                     | Admin + API | Criação edição exclusão e busca                 |         |
| ADM05 | Gerenciar times escudos estádio país e informações                         | /admin/catalogo                     | Admin + API | Criação edição exclusão e busca                 |         |
| ADM06 | Gerenciar jogadores foto time posição e nacionalidade                      | /admin/catalogo                     | Admin + API | Criação edição exclusão e busca                 |         |
| ADM07 | Gerenciar temporadas e formato específico da edição                        | /admin/catalogo                     | Admin + API | Inclui status e parâmetros                      |         |
| ADM08 | Configurar desempates e sua ordem                                          | Admin de competição e temporada     | Admin + API | Suporte varia conforme critério e uso           |         |
| ADM09 | Configurar vagas faixas cores destinos e regras por temporada              | /admin/catalogo > Regras            | Admin + API | Regras gerais com substituição por edição       |         |
| ADM10 | Cadastrar campeões e ajustes de pontuação                                  | /admin/catalogo > Regras            | Admin + API | Inclui punições ou bonificações manuais         |         |
| ADM11 | Gerenciar transferências e vínculos de time e jogador por temporada        | /admin/catalogo                     | Admin + API | Registros relacionados                          |         |
| ADM12 | Pesquisar escolher e salvar escudos de fonte externa                       | /admin/catalogo > Escudos           | Admin + API | Fonte football-logos.cc e armazenamento interno |         |
| ADM13 | Gerenciar partida placar horário árbitro escalações eventos e estatísticas | /admin/partidas e /admin/coleta/:id | Admin + API | Edição manual de dados do catálogo              |         |

**Admin da coleta**

| ID    | Funcionalidade                                          | Onde               | Situação         | Observação                                      | Decisão |
| ----- | ------------------------------------------------------- | ------------------ | ---------------- | ----------------------------------------------- | ------- |
| COL01 | Adicionar campeonato por link público do Sofascore      | /admin/sofascore   | Admin + API      | Seleciona torneio e temporadas                  |         |
| COL02 | Cadastro manual de liga e temporada                     | /admin/sofascore   | Admin + API      | Alternativa à descoberta pelo link              |         |
| COL03 | Buscar campeonato e carregar temporadas                 | /admin/sofascore   | Admin + API      | Depende do acesso à fonte ou dados conhecidos   |         |
| COL04 | Ativar desativar e remover ligas selecionadas           | /admin/sofascore   | Admin + API      | Não deve expandir automaticamente o escopo      |         |
| COL05 | Configurar coleta automática e frequência ou agenda     | /admin/sofascore   | Admin + servidor | Depende de worker em execução                   |         |
| COL06 | Enfileirar atualização individual ou de todas as ligas  | /admin/sofascore   | Admin + servidor | Executada no servidor                           |         |
| COL07 | Acompanhar fila progresso recursos falhas e cobertura   | /admin/sofascore   | Admin + API      | Inclui contagens do catálogo                    |         |
| COL08 | Baixar os dados coletados em JSON                       | /admin/sofascore   | Admin + API      | Exportação por liga e temporada                 |         |
| COL09 | Importar JSON ou HAR capturado no navegador             | /admin/sofascore   | Admin + API      | Arquivo até 50 MB com filtragem de escopo       |         |
| COL10 | Testar acesso do backend ao Sofascore                   | /admin/sofascore   | Admin + API      | Testa a conexão do servidor que atende o painel |         |
| COL11 | Revisar partidas encerradas e tentar recursos pendentes | Workers de coleta  | Servidor         | Inclui revisão posterior de jogos encerrados    |         |
| COL12 | Atualizar recursos detalhados durante jogos ao vivo     | Worker de placares | Servidor         | Placar e detalhes têm ciclos independentes      |         |

**Análises administrativas**

| ID    | Funcionalidade                                             | Onde                         | Situação        | Observação                                                   | Decisão |
| ----- | ---------------------------------------------------------- | ---------------------------- | --------------- | ------------------------------------------------------------ | ------- |
| ANA01 | Visão geral de estatísticas com filtros                    | /admin/analises              | Admin + API     | Usa os dados presentes no catálogo                           |         |
| ANA02 | Construtor de consultas por métrica e agrupamento          | /admin/analises > Consultas  | Admin + API     | Filtros por competição temporada e outros atributos          |         |
| ANA03 | Gráficos de barras histogramas quartis e tabela dinâmica   | Construtor de consultas      | Admin + API     | Boxplot apresentado como tabela de resumo                    |         |
| ANA04 | Comparar times técnicos jogadores e agregados              | /admin/analises > Comparador | Admin + API     | Depende de métricas disponíveis                              |         |
| ANA05 | Detectar padrões de gols cartões estádio xG e surpresas    | /admin/analises > Padrões    | Admin + API     | Padrões estatísticos sobre a base coletada                   |         |
| ANA06 | Correlação Pearson Spearman e regressão linear             | Ferramentas Estatísticas     | Admin + API     | Cálculos sobre métricas selecionadas                         |         |
| ANA07 | Intervalos de confiança teste t qui-quadrado e ANOVA       | Ferramentas Estatísticas     | Admin + API     | Resultados dependem da amostra e hipóteses do teste          |         |
| ANA08 | Simulação Monte Carlo por médias                           | Ferramentas Estatísticas     | Admin + API     | Separada da simulação do campeonato                          |         |
| ANA09 | Consultas salvas e histórico de consultas                  | API analytics e Django Admin | Somente backend | Não encontrei controles de salvar e carregar na tela atual   |         |
| ANA10 | Checklists notas de partida e cadastro de regras de alerta | API analytics e Django Admin | Somente backend | Não equivale a um sistema de alertas automáticos funcionando |         |
| ANA11 | Dispersão e mapa de gols                                   | API analytics                | Somente backend | Endpoints e hooks existem sem uso nas telas atuais           |         |

**Admin da operação**

| ID    | Funcionalidade                                           | Onde                          | Situação     | Observação                                                                 | Decisão |
| ----- | -------------------------------------------------------- | ----------------------------- | ------------ | -------------------------------------------------------------------------- | ------- |
| OPE01 | Gerenciar produtos preços estoque e benefícios           | /admin/loja > Produtos        | Admin + API  | Venda com Tackle ou dinheiro                                               |         |
| OPE02 | Consultar e administrar pedidos                          | /admin/loja > Pedidos         | Admin + API  | Depende das compras                                                        |         |
| OPE03 | Ajustar carteira Tackle por usuário                      | /admin/loja > Economia        | Admin + API  | Ajustes com descrição                                                      |         |
| OPE04 | Conceder assinaturas manualmente                         | /admin/loja > Assinaturas     | Admin + API  | Prazo ou permanente                                                        |         |
| OPE05 | Administrar bolões partidas participantes e resultados   | /admin/boloes                 | Admin + API  | Depende dos módulos de bolões e catálogo                                   |         |
| OPE06 | Premiar ranking com moeda virtual                        | /admin/ranking > Premiar      | Admin + API  | Distribuição administrativa                                                |         |
| OPE07 | Configurar pesos limites e categorias de reputação       | /admin/ranking > Configuração | Admin + API  | Afeta reputação e ranking                                                  |         |
| OPE08 | Gerenciar temporadas divisões ligas e grupos de usuários | /admin/liga                   | Admin + API  | Inclui formar grupos e processar fechamento                                |         |
| OPE09 | Gerenciar geografia e bots                               | /admin/liga                   | Admin + API  | Países estados regionais microrregiões cidades e bairros conforme o modelo |         |
| OPE10 | Admin nativo para usuários permissões planos e registros | /admin/ do backend            | Django Admin | Interface distinta do painel React                                         |         |

**Operação e recursos remanescentes**

| ID    | Funcionalidade                                                    | Onde                                | Situação          | Observação                                                                     | Decisão |
| ----- | ----------------------------------------------------------------- | ----------------------------------- | ----------------- | ------------------------------------------------------------------------------ | ------- |
| TEC01 | Banco compartilhado Neon para site admin e coletores              | Backend e workers                   | Servidor          | Dados não são transferidos apenas pelo envio do código ao GitHub               |         |
| TEC02 | Coleta de JSON autorizado e HTML com curl_cffi                    | Backend Sofascore                   | Servidor          | Depende de disponibilidade e bloqueios da fonte                                |         |
| TEC03 | Importação específica de calendário resultados e regras oficiais  | Comandos Premier League             | Servidor          | Fluxo específico da edição configurada não de todos os campeonatos             |         |
| TEC04 | Persistir imagens e servir escudos e fotos                        | Backend catálogo                    | Servidor          | Inclui restauração e comandos de download                                      |         |
| TEC05 | Cache compartilhado de dados e probabilidades                     | Backend e Neon                      | Servidor          | Invalidação por entradas versão placares e tempo ao vivo                       |         |
| TEC06 | API documentada por Swagger ReDoc e OpenAPI                       | /api/docs /api/redoc /api/schema    | Backend           | Ferramentas de integração                                                      |         |
| TEC07 | Cadastro de casas de apostas mercados cotações e oportunidades    | /api/odds e Django Admin            | Somente backend   | Remanescente não usado pela página atual de Probabilidades                     |         |
| TEC08 | Calculadoras EV Kelly retirada de margem e backtest               | /api/calculators                    | Somente backend   | Não estão na página atual Minhas Ferramentas                                   |         |
| TEC09 | Diário de apostas estratégias e apostas simuladas                 | /api/calculators e Django Admin     | Somente backend   | Modelos e APIs remanescentes sem tela pública atual                            |         |
| TEC10 | Configurações versões perfis de calibração e mapeamentos do motor | Django Admin e backend predictions  | Backend           | Existência do cadastro não comprova calibração histórica executada             |         |
| TEC11 | Configurações gerais e flags de funcionalidades                   | API accounts e Django Admin         | Backend           | Algumas chaves são consumidas no site e outras não têm efeito global conectado |         |
| TEC12 | Scraper antigo Node Playwright e tela antiga de coleta automática | scraper e AdminColetaAutomatica.tsx | Fora da navegação | Não constituem o fluxo atual do painel Sofascore                               |         |

# Inventário de funcionalidades — EntreOdds

Revisão de 4 de novembro de 2026. Escopo: rotas e componentes do frontend, chamadas à API, rotas e serviços do backend, administração e processos de coleta do código local.

Este é um inventário de implementação, não uma certificação de funcionamento em produção. Não foi necessário acessar contas de usuários, o banco Neon ou pagamentos. Alterações locais ainda não publicadas também fazem parte deste levantamento. A cobertura de uma tela esportiva depende dos dados efetivamente coletados.

Use os identificadores para registrar decisões como **manter**, **remover**, **ajustar** ou **avaliar depois**. A planilha CSV ao lado tem a mesma lista e uma coluna de decisão vazia. Nenhuma funcionalidade foi removida ou alterada durante este levantamento.

**Como interpretar a situação**

| Situação                       | Significado                                                                              |
| ------------------------------ | ---------------------------------------------------------------------------------------- |
| Tela                           | Interface encontrada na navegação atual.                                                 |
| Tela + API / Tela + dados      | Interface e ligação com o backend encontradas. Não significa teste completo em produção. |
| Tela + servidor                | Interface vinculada a serviços ou processos de atualização.                              |
| Admin + API / Admin + servidor | Função acessível no painel administrativo React e implementada no backend.               |
| Servidor                       | Lógica em serviço, worker ou comando, sem necessidade de tela própria.                   |
| Backend / Somente backend      | Estrutura, API ou operação administrativa sem tela atual correspondente no frontend.     |
| Django Admin                   | Administração nativa do backend, distinta do painel React.                               |
| Fora da navegação              | Arquivo ou componente existente, sem ligação às páginas atuais.                          |
| Parcial                        | Interface presente, mas com uma limitação específica identificada.                       |

**Pontos que influenciam a escolha**

- O cadastro de campeonatos não se limita mais à Premier League. As seleções do admin definem o escopo. O README da raiz ainda contém descrições antigas sobre exclusividade da Premier League e ausência de acesso a JSON.
- Probabilidades estatísticas de futebol e o módulo antigo de cotações de casas de apostas são recursos distintos. A página atual de Probabilidades usa o motor próprio.
- Minhas Ferramentas contém artigos salvos. As calculadoras antigas, diário e simulações de apostas continuam nas APIs, sem tela correspondente nessa página.
- O simulador manual de tabela e a linha do tempo alternativa estão no código, mas não estão acessíveis na página atual de campeonatos.
- A Liga da comunidade é uma competição entre usuários, não o cadastro de ligas de futebol. Sua geografia e seus bots pertencem a esse módulo.
- Resolver palpites públicos e mercados de bolões tem implementação administrativa. Não foi encontrada uma ligação automática desses serviços com o apito final dos jogos reais.
- A API de notificações existe. Não foi encontrada uma central de notificações ou sino conectado ao site atual.
- Gráficos de momentum, mapas de finalizações e posições médias não têm uma visualização própria conectada à página atual da partida. Há recursos de coleta e preservação de dados além do que as telas mostram. O mapa de calor individual tem visualização no card do jogador.
- Recuperação de senha por email, login social, aplicativo móvel, notificações push e integração ativa com Oddspedia não foram encontrados nas rotas e fluxos atuais. Eles não foram contados como funcionalidades implementadas.

**Dependências para decidir o que retirar**

| Recurso                             | Dependências principais                                                                        |
| ----------------------------------- | ---------------------------------------------------------------------------------------------- |
| Estatísticas e perfis esportivos    | Catálogo, dados coletados, campeonatos e temporadas selecionados.                              |
| Jogos ao vivo                       | Catálogo, cache compartilhado, acesso à fonte e processos de confirmação.                      |
| Probabilidades das partidas         | Histórico esportivo e motor de previsão.                                                       |
| Probabilidades do campeonato        | Histórico encerrado suficiente, formato, regras, participantes e placares ao vivo disponíveis. |
| Palpites públicos                   | Conta, partida, previsão e resolução de resultados.                                            |
| Ranking, reputação, XP e conquistas | Conta e eventos dos palpites públicos.                                                         |
| Liga entre usuários                 | Conta, geografia, grupos, temporadas e palpites públicos resolvidos.                           |
| Bolões                              | Conta, catálogo esportivo, previsões, fichas e resolução dos resultados.                       |
| Tackle                              | Carteiras, transações, loja e recompensas dos módulos mantidos.                                |
| Loja e Premium                      | Conta, catálogo de produtos ou planos e configuração de cobrança quando houver pagamento real. |
| Comentários, seguidores e feed      | Contas e módulo social.                                                                        |
| Artigos salvos                      | Conta e conteúdo editorial.                                                                    |

**Arquivos usados para conferir o inventário**

| Área                     | Pontos de entrada no código                                                                                                                                                                                            |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Rotas e navegação        | [App.tsx](../frontend-eo/src/App.tsx), [AdminLayout.tsx](../frontend-eo/src/layouts/AdminLayout.tsx), [Navbar.tsx](../frontend-eo/src/components/layout/Navbar.tsx).                                                   |
| Conteúdo editorial       | [ArticleView.tsx](../frontend-eo/src/components/articles/ArticleView.tsx), [AdminArticleForm.tsx](../frontend-eo/src/pages/admin/AdminArticleForm.tsx), [content/views.py](../backend-eo/apps/content/views.py).       |
| Campeonatos e chaves     | [Estatisticas.tsx](../frontend-eo/src/pages/Estatisticas.tsx), [KnockoutBracket.tsx](../frontend-eo/src/components/stats/KnockoutBracket.tsx).                                                                         |
| Perfis esportivos        | [EntityProfile.tsx](../frontend-eo/src/components/stats/EntityProfile.tsx), [catalog/profiles.py](../backend-eo/apps/catalog/profiles.py).                                                                             |
| Partidas                 | [MatchPage.tsx](../frontend-eo/src/pages/MatchPage.tsx), [PlayerMatchCard.tsx](../frontend-eo/src/components/match/PlayerMatchCard.tsx).                                                                               |
| Probabilidades           | [predictions/engine.py](../backend-eo/apps/predictions/engine.py), [predictions/inplay.py](../backend-eo/apps/predictions/inplay.py), [sofascore/season_forecast.py](../backend-eo/apps/sofascore/season_forecast.py). |
| Atualização ao vivo      | [sofascore/live.py](../backend-eo/apps/sofascore/live.py), [live_overlay.py](../backend-eo/apps/sofascore/live_overlay.py), [useLiveMatches.ts](../frontend-eo/src/hooks/useLiveMatches.ts).                           |
| Coleta e controle        | [AdminSofascore.tsx](../frontend-eo/src/pages/admin/AdminSofascore.tsx), [sofascore/views.py](../backend-eo/apps/sofascore/views.py), [sync.py](../backend-eo/apps/sofascore/sync.py).                                 |
| Contas e perfis          | [Settings.tsx](../frontend-eo/src/pages/Settings.tsx), [Profile.tsx](../frontend-eo/src/pages/Profile.tsx), [accounts/views.py](../backend-eo/apps/accounts/views.py).                                                 |
| Social e palpites        | [social/views.py](../backend-eo/apps/social/views.py), [social/services.py](../backend-eo/apps/social/services.py), [calculators/services.py](../backend-eo/apps/calculators/services.py).                             |
| Bolões e Liga            | [boloes/views.py](../backend-eo/apps/boloes/views.py), [liga/views.py](../backend-eo/apps/liga/views.py), [Comunidade.tsx](../frontend-eo/src/pages/Comunidade.tsx).                                                   |
| Loja e cobrança          | [Loja.tsx](../frontend-eo/src/pages/Loja.tsx), [Premium.tsx](../frontend-eo/src/pages/Premium.tsx), [billing/stripe_service.py](../backend-eo/apps/billing/stripe_service.py).                                         |
| Catálogo administrativo  | [AdminCatalog.tsx](../frontend-eo/src/pages/admin/AdminCatalog.tsx), [RegrasTab.tsx](../frontend-eo/src/pages/admin/catalog/RegrasTab.tsx).                                                                            |
| Análises administrativas | [AdminAnalytics.tsx](../frontend-eo/src/pages/admin/AdminAnalytics.tsx), [analytics/views.py](../backend-eo/apps/analytics/views.py).                                                                                  |
| Recursos remanescentes   | [odds/urls.py](../backend-eo/apps/odds/urls.py), [calculators/urls.py](../backend-eo/apps/calculators/urls.py), [CompetitionSimulator.tsx](../frontend-eo/src/components/stats/CompetitionSimulator.tsx).              |

**Lista completa para decisão**

Total: 175 itens em 18 áreas.

**Navegação**

| ID    | Funcionalidade                                               | Onde                         | Situação   | Observação                                                | Decisão |
| ----- | ------------------------------------------------------------ | ---------------------------- | ---------- | --------------------------------------------------------- | ------- |
| NAV01 | Página inicial com destaques editoriais e seções de artigos  | /                            | Tela + API | Depende de artigos publicados                             |         |
| NAV02 | Menu de Notícias Análises Estatísticas e Probabilidades      | Cabeçalho                    | Tela       | Quatro seções principais                                  |         |
| NAV03 | Busca de artigos com atalho Ctrl K                           | Busca do cabeçalho           | Tela + API | A busca atual não é uma busca global de times e jogadores |         |
| NAV04 | Tema claro e escuro                                          | Menu superior                | Tela       | Preferência persistida no navegador                       |         |
| NAV05 | Layout adaptado a celular e menu móvel                       | Site público e admin         | Tela       | Tabelas largas podem ter rolagem horizontal               |         |
| NAV06 | Data relógio e título da seção no cabeçalho                  | Cabeçalho                    | Tela       | Local do cabeçalho fixado como Curitiba                   |         |
| NAV07 | Menu da conta e links para áreas pessoais                    | Menu do usuário              | Tela       | Depende de login                                          |         |
| NAV08 | Rodapé páginas explicativas e página de endereço inexistente | Rodapé e rota não encontrada | Tela       | Inclui Regulamento e Reputação                            |         |

**Editorial**

| ID   | Funcionalidade                                            | Onde                                                     | Situação    | Observação                                                 | Decisão |
| ---- | --------------------------------------------------------- | -------------------------------------------------------- | ----------- | ---------------------------------------------------------- | ------- |
| ED01 | Listagem de notícias                                      | /noticias                                                | Tela + API  | Conteúdo cadastrado pela equipe                            |         |
| ED02 | Listagem de análises                                      | /analises                                                | Tela + API  | Conteúdo cadastrado pela equipe                            |         |
| ED03 | Página completa de artigo                                 | /artigo/:slug e /football/:categoria/:campeonato/:numero | Tela + API  | Título subtítulo conteúdo autor e data                     |         |
| ED04 | Tags e associação de artigo a campeonato e times          | Listagens e artigos                                      | Tela + API  | Metadados editoriais                                       |         |
| ED05 | Artigos em destaque na página inicial                     | /                                                        | Tela + API  | Campo de destaque no cadastro                              |         |
| ED06 | Blocos de métricas projeção forma recente e notas táticas | Página do artigo                                         | Tela + API  | Preenchimento editorial estruturado não geração automática |         |
| ED07 | Indicador de confiança da análise                         | Página do artigo                                         | Tela + API  | Percentual informado no artigo                             |         |
| ED08 | Salvar e remover artigos da coleção pessoal               | Artigos /ferramentas e /configuracoes                    | Tela + API  | Depende de login                                           |         |
| ED09 | Comentários e respostas em artigos                        | Página do artigo                                         | Tela + API  | Depende de login para escrever                             |         |
| ED10 | Cadastro de autores com biografia                         | Admin de conteúdo                                        | Admin + API | Autores vinculáveis aos artigos                            |         |

**Campeonatos**

| ID    | Funcionalidade                                                  | Onde                         | Situação          | Observação                                                                  | Decisão |
| ----- | --------------------------------------------------------------- | ---------------------------- | ----------------- | --------------------------------------------------------------------------- | ------- |
| CAM01 | Catálogo de campeonatos agrupado por país                       | /estatisticas                | Tela + API        | Somente ligas e temporadas selecionadas no admin                            |         |
| CAM02 | Seleção e navegação entre temporadas                            | /estatisticas/:competitionId | Tela + API        | Depende de temporadas cadastradas                                           |         |
| CAM03 | Tabela de classificação com J V E D GP GC SG e pontos           | Aba Classificação            | Tela + API        | Regras e ajustes por edição                                                 |         |
| CAM04 | Zonas coloridas de classificação acesso rebaixamento e playoffs | Tabela e legenda             | Tela + API        | Cores diretas e indiretas diferenciadas                                     |         |
| CAM05 | Classificação por grupos e por fases                            | Aba da fase                  | Tela + API        | Depende do formato e dos dados do campeonato                                |         |
| CAM06 | Lista de jogos por rodada fase e ordem cronológica              | Aba Partidas                 | Tela + API        | Mostra resultados e horários de jogos futuros                               |         |
| CAM07 | Artilharia                                                      | Aba Artilheiros              | Tela + API        | Depende da cobertura coletada                                               |         |
| CAM08 | Chaveamento horizontal de mata-mata com navegação por fase      | Aba Chave                    | Tela + API        | Fases anteriores colapsam e final integra a árvore                          |         |
| CAM09 | Placares de ida volta agregado e pênaltis                       | Chaveamento                  | Tela + API        | Cartões mantêm dimensões e espaço para pênaltis                             |         |
| CAM10 | Playoffs separados do mata-mata principal                       | Aba Playoffs                 | Tela + API        | Inclui variantes de acesso e rebaixamento                                   |         |
| CAM11 | Cartão de classificação direta para a fase seguinte             | Chaveamento                  | Tela + API        | Exige confirmação do avanço na chave para não confundir adversário pendente |         |
| CAM12 | Simulador manual de resultados e classificação                  | CompetitionSimulator.tsx     | Fora da navegação | Componente existe mas não é utilizado pelas páginas atuais                  |         |
| CAM13 | Linha do tempo alternativa de rodadas                           | CompetitionTimeline.tsx      | Fora da navegação | Componente existe sem ligação à página atual                                |         |

**Ao vivo**

| ID     | Funcionalidade                                                     | Onde                    | Situação          | Observação                                                                    | Decisão |
| ------ | ------------------------------------------------------------------ | ----------------------- | ----------------- | ----------------------------------------------------------------------------- | ------- |
| LIVE01 | Faixa de jogos ao vivo entre a data e o relógio                    | Cabeçalho               | Tela + servidor   | Escudos placar minuto e pulso visual                                          |         |
| LIVE02 | Rolagem contínua apenas quando os jogos não cabem                  | Cabeçalho               | Tela              | Pausa com foco ou mouse e respeita movimento reduzido                         |         |
| LIVE03 | Clique no jogo ao vivo abre a partida                              | Cabeçalho               | Tela              | Ligação com a página da partida                                               |         |
| LIVE04 | Atualização de placar e status na lista de jogos e na partida      | Partidas e detalhes     | Tela + servidor   | Consultas periódicas de cinco segundos no frontend                            |         |
| LIVE05 | Indicador de time jogando na classificação                         | Tabela de classificação | Tela + servidor   | Placar orientado pela perspectiva do time da linha                            |         |
| LIVE06 | Tabela provisória com pontos e resultados durante o jogo           | Tabela de classificação | Tela + servidor   | Evita somar a partida duas vezes                                              |         |
| LIVE07 | Destaque pulsante em V E D e pontos                                | Tabela de classificação | Tela              | Vitória verde empate azul derrota vermelha sem destaque ao vivo em GP GC e SG |         |
| LIVE08 | Preservação do último placar em falha de atualização               | Cabeçalho               | Tela + servidor   | Não encerra um jogo apenas pelo tempo decorrido                               |         |
| LIVE09 | Confirmação individual de encerramento e consolidação do resultado | Backend e workers       | Servidor          | Depende de acesso à fonte e processos ativos                                  |         |
| LIVE10 | Seção alternativa de jogos ao vivo na página inicial               | LiveGamesSection.tsx    | Fora da navegação | O componente separado não é utilizado pela Home atual                         |         |

**Partidas**

| ID    | Funcionalidade                                                    | Onde                | Situação   | Observação                                                          | Decisão |
| ----- | ----------------------------------------------------------------- | ------------------- | ---------- | ------------------------------------------------------------------- | ------- |
| PAR01 | Cabeçalho com times escudos resultado data rodada e status        | /partidas/:matchId  | Tela + API | Horário de Brasília para partidas futuras                           |         |
| PAR02 | Estádio árbitro e informações da partida                          | Página da partida   | Tela + API | Depende dos dados coletados                                         |         |
| PAR03 | Estatísticas completas agrupadas por tipo                         | Aba Estatísticas    | Tela + API | Mostra as métricas disponíveis em vez de limitar a sete indicadores |         |
| PAR04 | Filtro de estatísticas por jogo completo primeiro e segundo tempo | Aba Estatísticas    | Tela + API | Períodos dependem da cobertura da fonte                             |         |
| PAR05 | Escalação com titulares reservas capitão formação e notas         | Aba Escalações      | Tela + API | Apresentação atual em listas dos dois times                         |         |
| PAR06 | Card de desempenho do jogador naquela partida                     | Clique na escalação | Tela + API | Métricas individuais nota e link ao perfil                          |         |
| PAR07 | Mapa de calor do jogador                                          | Card do jogador     | Tela + API | Só aparece quando os pontos foram coletados                         |         |
| PAR08 | Linha de eventos com gols cartões e substituições                 | Aba Eventos         | Tela + API | Depende da cobertura da fonte                                       |         |
| PAR09 | Histórico de confrontos entre os times                            | Aba Histórico       | Tela + API | Restrito ao histórico disponível no catálogo                        |         |
| PAR10 | Previsões estatísticas e palpites públicos                        | Aba Previsões       | Tela + API | Palpites só podem ser registrados antes do jogo                     |         |

**Perfis esportivos**

| ID    | Funcionalidade                                    | Onde                   | Situação   | Observação                                                   | Decisão |
| ----- | ------------------------------------------------- | ---------------------- | ---------- | ------------------------------------------------------------ | ------- |
| PER01 | Página própria de time                            | /times/:teamId         | Tela + API | Escudo país estádio e dados disponíveis                      |         |
| PER02 | Página própria de jogador                         | /jogadores/:playerId   | Tela + API | Foto posição camisa nacionalidade e clube quando disponíveis |         |
| PER03 | Página própria de árbitro                         | /arbitros/:refereeName | Tela + API | Partidas e métricas agregadas disponíveis                    |         |
| PER04 | Filtros por campeonato e temporada                | Perfis esportivos      | Tela + API | Respeita o recorte selecionado                               |         |
| PER05 | Alternância entre totais e médias por jogo        | Perfis esportivos      | Tela + API | Notas e percentuais não são somados                          |         |
| PER06 | Busca de métricas e tamanho da amostra            | Perfis esportivos      | Tela + API | Indica quantos jogos têm a estatística                       |         |
| PER07 | Lista de partidas do time jogador ou árbitro      | Perfis esportivos      | Tela + API | Links para os detalhes                                       |         |
| PER08 | Elenco e acesso aos jogadores pelo perfil do time | Perfil do time         | Tela + API | Depende dos vínculos coletados                               |         |
| PER09 | Endereços legíveis para times e jogadores         | Perfis esportivos      | Tela + API | Identificadores antigos continuam aceitos                    |         |

**Probabilidades**

| ID    | Funcionalidade                                                        | Onde                           | Situação        | Observação                                                                                  | Decisão |
| ----- | --------------------------------------------------------------------- | ------------------------------ | --------------- | ------------------------------------------------------------------------------------------- | ------- |
| PRO01 | Painel das próximas partidas por campeonato                           | /probabilidades                | Tela + API      | Lista atual limitada a doze partidas futuras por seleção                                    |         |
| PRO02 | Probabilidades de vitória empate e derrota                            | Lista e página da partida      | Tela + API      | Modelo estatístico próprio                                                                  |         |
| PRO03 | Gols esperados e força ofensiva e defensiva                           | Aba Previsões                  | Tela + API      | Base na temporada e competição disponíveis                                                  |         |
| PRO04 | Grupos de previsões de gols e resultados                              | Aba Previsões                  | Tela + API      | Inclui dupla chance empate anula ambos marcam placares exatos totais handicap e combinações |         |
| PRO05 | Previsões de tempos escanteios cartões chutes defesas faltas e passes | Previsões antes do jogo        | Tela + API      | Dependem das médias de entrada disponíveis                                                  |         |
| PRO06 | Probabilidades da partida condicionadas ao placar e tempo restante    | Previsões ao vivo              | Tela + servidor | Considera xG ao vivo quando disponível e restringe os tipos de previsão ao modelo suportado |         |
| PRO07 | Probabilidades de título copas acesso playoffs e rebaixamento         | Classificação > Probabilidades | Tela + servidor | Para campeonatos de pontos corridos com formato e histórico suficientes                     |         |
| PRO08 | Simulações do campeonato condicionadas aos jogos ao vivo              | Classificação > Probabilidades | Tela + servidor | Fixa gols já marcados e simula apenas o restante de cada partida                            |         |
| PRO09 | Jogos e pontos ainda disputáveis e teto de pontuação por time         | Tabela de probabilidades       | Tela + API      | Limites consideram partidas que ainda não terminaram                                        |         |
| PRO10 | Exibição de 0% e 100% somente com prova matemática                    | Tabela de probabilidades       | Tela + API      | Extremos sem prova aparecem como menor que 0,1% ou maior que 99,9%                          |         |
| PRO11 | Explicação do método amostra e regulamento                            | Tabela de probabilidades       | Tela + API      | Projeções são experimentais e não têm calibração histórica comprovada                       |         |

**Conta**

| ID    | Funcionalidade                                         | Onde                          | Situação   | Observação                                             | Decisão |
| ----- | ------------------------------------------------------ | ----------------------------- | ---------- | ------------------------------------------------------ | ------- |
| CON01 | Cadastro login saída e renovação de sessão             | /cadastro e /entrar           | Tela + API | Autenticação por email e senha                         |         |
| CON02 | Cadastro por convite e validação de código             | /convite/:code                | Tela + API | Pode depender da configuração de cadastro por convite  |         |
| CON03 | Editar nome biografia avatar e banner                  | /configuracoes                | Tela + API | Upload de imagem disponível                            |         |
| CON04 | Alterar senha autenticado                              | /configuracoes                | Tela + API | Não equivale a recuperação de senha por email          |         |
| CON05 | Configurar visibilidade do perfil público              | /configuracoes                | Tela + API | Opções de privacidade do perfil                        |         |
| CON06 | Perfil público com estatísticas e gráficos de palpites | /perfil/:username             | Tela + API | Inclui desempenho por mercado e faixa de probabilidade |         |
| CON07 | Artigos salvos na conta                                | /configuracoes e /ferramentas | Tela + API | São duas entradas para o mesmo recurso                 |         |
| CON08 | Saldo e histórico da moeda virtual Tackle              | /configuracoes                | Tela + API | Carteira interna                                       |         |
| CON09 | Visualizar e cancelar assinatura                       | /configuracoes                | Tela + API | Depende da assinatura e da configuração do Stripe      |         |

**Comunidade**

| ID    | Funcionalidade                                                | Onde                     | Situação        | Observação                                                           | Decisão |
| ----- | ------------------------------------------------------------- | ------------------------ | --------------- | -------------------------------------------------------------------- | ------- |
| SOC01 | Registrar palpite público antes do jogo                       | Aba Previsões da partida | Tela + API      | Sem dinheiro real e com escala de confiança                          |         |
| SOC02 | Histórico e desempenho dos palpites                           | Perfil público           | Tela + API      | Inclui acertos resultados e pontuação em unidades                    |         |
| SOC03 | Resolver palpite como ganho perdido ou anulado                | API administrativa       | Somente backend | Não encontrei liquidação automática ligada ao apito final            |         |
| SOC04 | XP níveis e categorias de reputação                           | Perfil e ranking         | Tela + servidor | Atualizados pelos eventos de palpites                                |         |
| SOC05 | Conquistas e sequências                                       | Perfil público           | Tela + servidor | Dependem dos gatilhos implementados                                  |         |
| SOC06 | Ranking geral semanal mensal por temporada campeonato ou país | /comunidade > Ranking    | Tela + API      | Busca de usuário e filtros                                           |         |
| SOC07 | Seguir e deixar de seguir usuários                            | Perfil e sugestões       | Tela + API      | Rede de seguidores                                                   |         |
| SOC08 | Sugestões de usuários para seguir                             | /feed                    | Tela + API      | Depende de perfis cadastrados                                        |         |
| SOC09 | Feed de atividades e atividade recente do perfil              | /feed e perfil           | Parcial         | O emissor de eventos encontrado cobre principalmente subida de nível |         |
| SOC10 | Notificações e marcação de leitura                            | API social               | Somente backend | Não encontrei central ou sino conectado às telas                     |         |
| SOC11 | Página explicativa de reputação e XP                          | /reputacao               | Tela            | Explica os componentes e categorias                                  |         |

**Bolões**

| ID    | Funcionalidade                                               | Onde                     | Situação    | Observação                                                           | Decisão |
| ----- | ------------------------------------------------------------ | ------------------------ | ----------- | -------------------------------------------------------------------- | ------- |
| BOL01 | Listar bolões e consultar detalhes                           | /comunidade e /bolao/:id | Tela + API  | Salas com fichas virtuais                                            |         |
| BOL02 | Criar bolão com campeonato temporada datas e fichas iniciais | /boloes/criar            | Tela + API  | Restrito a Premium ou administração                                  |         |
| BOL03 | Entrar no bolão e visualizar participantes                   | /bolao/:id               | Tela + API  | Regras de participação aplicadas no backend                          |         |
| BOL04 | Palpitar com fichas nos resultados disponíveis               | Página do bolão          | Tela + API  | Probabilidades oriundas do motor                                     |         |
| BOL05 | Ranking e saldo de fichas por participante                   | Página do bolão          | Tela + API  | Resultados dependem da resolução dos palpites                        |         |
| BOL06 | Importar partidas do catálogo para o bolão                   | Admin e página do bolão  | Admin + API | Operação administrativa                                              |         |
| BOL07 | Resolver mercados anular palpites e finalizar bolão          | Admin e página do bolão  | Admin + API | Não encontrei ligação automática de liquidação ao encerramento real  |         |
| BOL08 | Distribuir prêmios em Tackle ao finalizar                    | Backend do bolão         | Servidor    | Depende da finalização administrativa e das recompensas configuradas |         |

**Liga entre usuários**

| ID    | Funcionalidade                                          | Onde                    | Situação         | Observação                                                           | Decisão |
| ----- | ------------------------------------------------------- | ----------------------- | ---------------- | -------------------------------------------------------------------- | ------- |
| LIG01 | Definir origem geográfica do usuário                    | /comunidade > Liga      | Tela + API       | É uma competição de usuários separada dos campeonatos de futebol     |         |
| LIG02 | Visualizar liga divisão grupo e classificação pessoal   | /comunidade > Liga      | Tela + API       | Depende de grupos formados                                           |         |
| LIG03 | Pirâmide territorial de divisões                        | Admin Liga e backend    | Admin + servidor | Domicílio bairro cidade regional estado e país conforme configuração |         |
| LIG04 | Formação de grupos por temporada                        | Admin Liga              | Admin + API      | Operação administrativa                                              |         |
| LIG05 | Pontuar a Liga a partir de palpites públicos resolvidos | Backend Liga            | Servidor         | Depende do sistema de palpites                                       |         |
| LIG06 | Promoção rebaixamento títulos recordes e histórico      | Admin Liga e backend    | Admin + servidor | Processamento ao fechar a temporada                                  |         |
| LIG07 | Bots para preencher grupos                              | Admin Liga              | Admin + API      | Pode criar e remover bots por origem                                 |         |
| LIG08 | Recompensas por temporada da Liga                       | Backend Liga e economia | Servidor         | Depende de fechamento e configuração                                 |         |

**Loja e economia**

| ID    | Funcionalidade                                  | Onde                  | Situação        | Observação                                      | Decisão |
| ----- | ----------------------------------------------- | --------------------- | --------------- | ----------------------------------------------- | ------- |
| LOJ01 | Catálogo de produtos                            | /loja                 | Tela + API      | Produtos cadastrados no admin                   |         |
| LOJ02 | Compra de produtos com Tackle                   | /loja                 | Tela + API      | Valida saldo estoque e concede acesso           |         |
| LOJ03 | Compra de produtos por cartão via Stripe        | /loja                 | Tela + API      | Exige credenciais preços e webhook configurados |         |
| LOJ04 | Pedidos do próprio usuário                      | /loja > Meus pedidos  | Tela + API      | Histórico e status                              |         |
| LOJ05 | Concessão de acesso ao produto digital comprado | Backend billing       | Servidor        | Depende do tipo de benefício cadastrado         |         |
| LOJ06 | Crédito débito e extrato de Tackle              | Conta admin e backend | Tela + servidor | Compartilhado com recompensas                   |         |

**Premium**

| ID    | Funcionalidade                                      | Onde                     | Situação        | Observação                                   | Decisão |
| ----- | --------------------------------------------------- | ------------------------ | --------------- | -------------------------------------------- | ------- |
| PRE01 | Listagem e comparação de planos                     | /premium                 | Tela + API      | Benefícios e preços vêm do cadastro          |         |
| PRE02 | Checkout de assinatura e acesso Premium             | /premium                 | Tela + API      | Exige configuração do Stripe e seus webhooks |         |
| PRE03 | Renovação cancelamento e expiração de assinatura    | Conta e backend billing  | Tela + servidor | Depende dos eventos do provedor              |         |
| PRE04 | Concessão manual de Premium por prazo ou permanente | Admin Loja > Assinaturas | Admin + API     | Não exige compra do usuário                  |         |

**Admin editorial e catálogo**

| ID    | Funcionalidade                                                             | Onde                                | Situação    | Observação                                      | Decisão |
| ----- | -------------------------------------------------------------------------- | ----------------------------------- | ----------- | ----------------------------------------------- | ------- |
| ADM01 | Painel com contagens de artigos usuários e ligas                           | /admin                              | Admin + API | Acesso administrativo                           |         |
| ADM02 | Criar editar excluir publicar arquivar e destacar artigos                  | /admin/conteudo                     | Admin + API | Inclui rascunho e metadados editoriais          |         |
| ADM03 | Gerenciar autores                                                          | /admin/conteudo                     | Admin + API | Cadastro biografia e status                     |         |
| ADM04 | Gerenciar competições países formatos e imagens                            | /admin/catalogo                     | Admin + API | Criação edição exclusão e busca                 |         |
| ADM05 | Gerenciar times escudos estádio país e informações                         | /admin/catalogo                     | Admin + API | Criação edição exclusão e busca                 |         |
| ADM06 | Gerenciar jogadores foto time posição e nacionalidade                      | /admin/catalogo                     | Admin + API | Criação edição exclusão e busca                 |         |
| ADM07 | Gerenciar temporadas e formato específico da edição                        | /admin/catalogo                     | Admin + API | Inclui status e parâmetros                      |         |
| ADM08 | Configurar desempates e sua ordem                                          | Admin de competição e temporada     | Admin + API | Suporte varia conforme critério e uso           |         |
| ADM09 | Configurar vagas faixas cores destinos e regras por temporada              | /admin/catalogo > Regras            | Admin + API | Regras gerais com substituição por edição       |         |
| ADM10 | Cadastrar campeões e ajustes de pontuação                                  | /admin/catalogo > Regras            | Admin + API | Inclui punições ou bonificações manuais         |         |
| ADM11 | Gerenciar transferências e vínculos de time e jogador por temporada        | /admin/catalogo                     | Admin + API | Registros relacionados                          |         |
| ADM12 | Pesquisar escolher e salvar escudos de fonte externa                       | /admin/catalogo > Escudos           | Admin + API | Fonte football-logos.cc e armazenamento interno |         |
| ADM13 | Gerenciar partida placar horário árbitro escalações eventos e estatísticas | /admin/partidas e /admin/coleta/:id | Admin + API | Edição manual de dados do catálogo              |         |

**Admin da coleta**

| ID    | Funcionalidade                                          | Onde               | Situação         | Observação                                      | Decisão |
| ----- | ------------------------------------------------------- | ------------------ | ---------------- | ----------------------------------------------- | ------- |
| COL01 | Adicionar campeonato por link público do Sofascore      | /admin/sofascore   | Admin + API      | Seleciona torneio e temporadas                  |         |
| COL02 | Cadastro manual de liga e temporada                     | /admin/sofascore   | Admin + API      | Alternativa à descoberta pelo link              |         |
| COL03 | Buscar campeonato e carregar temporadas                 | /admin/sofascore   | Admin + API      | Depende do acesso à fonte ou dados conhecidos   |         |
| COL04 | Ativar desativar e remover ligas selecionadas           | /admin/sofascore   | Admin + API      | Não deve expandir automaticamente o escopo      |         |
| COL05 | Configurar coleta automática e frequência ou agenda     | /admin/sofascore   | Admin + servidor | Depende de worker em execução                   |         |
| COL06 | Enfileirar atualização individual ou de todas as ligas  | /admin/sofascore   | Admin + servidor | Executada no servidor                           |         |
| COL07 | Acompanhar fila progresso recursos falhas e cobertura   | /admin/sofascore   | Admin + API      | Inclui contagens do catálogo                    |         |
| COL08 | Baixar os dados coletados em JSON                       | /admin/sofascore   | Admin + API      | Exportação por liga e temporada                 |         |
| COL09 | Importar JSON ou HAR capturado no navegador             | /admin/sofascore   | Admin + API      | Arquivo até 50 MB com filtragem de escopo       |         |
| COL10 | Testar acesso do backend ao Sofascore                   | /admin/sofascore   | Admin + API      | Testa a conexão do servidor que atende o painel |         |
| COL11 | Revisar partidas encerradas e tentar recursos pendentes | Workers de coleta  | Servidor         | Inclui revisão posterior de jogos encerrados    |         |
| COL12 | Atualizar recursos detalhados durante jogos ao vivo     | Worker de placares | Servidor         | Placar e detalhes têm ciclos independentes      |         |

**Análises administrativas**

| ID    | Funcionalidade                                             | Onde                         | Situação        | Observação                                                   | Decisão |
| ----- | ---------------------------------------------------------- | ---------------------------- | --------------- | ------------------------------------------------------------ | ------- |
| ANA01 | Visão geral de estatísticas com filtros                    | /admin/analises              | Admin + API     | Usa os dados presentes no catálogo                           |         |
| ANA02 | Construtor de consultas por métrica e agrupamento          | /admin/analises > Consultas  | Admin + API     | Filtros por competição temporada e outros atributos          |         |
| ANA03 | Gráficos de barras histogramas quartis e tabela dinâmica   | Construtor de consultas      | Admin + API     | Boxplot apresentado como tabela de resumo                    |         |
| ANA04 | Comparar times técnicos jogadores e agregados              | /admin/analises > Comparador | Admin + API     | Depende de métricas disponíveis                              |         |
| ANA05 | Detectar padrões de gols cartões estádio xG e surpresas    | /admin/analises > Padrões    | Admin + API     | Padrões estatísticos sobre a base coletada                   |         |
| ANA06 | Correlação Pearson Spearman e regressão linear             | Ferramentas Estatísticas     | Admin + API     | Cálculos sobre métricas selecionadas                         |         |
| ANA07 | Intervalos de confiança teste t qui-quadrado e ANOVA       | Ferramentas Estatísticas     | Admin + API     | Resultados dependem da amostra e hipóteses do teste          |         |
| ANA08 | Simulação Monte Carlo por médias                           | Ferramentas Estatísticas     | Admin + API     | Separada da simulação do campeonato                          |         |
| ANA09 | Consultas salvas e histórico de consultas                  | API analytics e Django Admin | Somente backend | Não encontrei controles de salvar e carregar na tela atual   |         |
| ANA10 | Checklists notas de partida e cadastro de regras de alerta | API analytics e Django Admin | Somente backend | Não equivale a um sistema de alertas automáticos funcionando |         |
| ANA11 | Dispersão e mapa de gols                                   | API analytics                | Somente backend | Endpoints e hooks existem sem uso nas telas atuais           |         |

**Admin da operação**

| ID    | Funcionalidade                                           | Onde                          | Situação     | Observação                                                                 | Decisão |
| ----- | -------------------------------------------------------- | ----------------------------- | ------------ | -------------------------------------------------------------------------- | ------- |
| OPE01 | Gerenciar produtos preços estoque e benefícios           | /admin/loja > Produtos        | Admin + API  | Venda com Tackle ou dinheiro                                               |         |
| OPE02 | Consultar e administrar pedidos                          | /admin/loja > Pedidos         | Admin + API  | Depende das compras                                                        |         |
| OPE03 | Ajustar carteira Tackle por usuário                      | /admin/loja > Economia        | Admin + API  | Ajustes com descrição                                                      |         |
| OPE04 | Conceder assinaturas manualmente                         | /admin/loja > Assinaturas     | Admin + API  | Prazo ou permanente                                                        |         |
| OPE05 | Administrar bolões partidas participantes e resultados   | /admin/boloes                 | Admin + API  | Depende dos módulos de bolões e catálogo                                   |         |
| OPE06 | Premiar ranking com moeda virtual                        | /admin/ranking > Premiar      | Admin + API  | Distribuição administrativa                                                |         |
| OPE07 | Configurar pesos limites e categorias de reputação       | /admin/ranking > Configuração | Admin + API  | Afeta reputação e ranking                                                  |         |
| OPE08 | Gerenciar temporadas divisões ligas e grupos de usuários | /admin/liga                   | Admin + API  | Inclui formar grupos e processar fechamento                                |         |
| OPE09 | Gerenciar geografia e bots                               | /admin/liga                   | Admin + API  | Países estados regionais microrregiões cidades e bairros conforme o modelo |         |
| OPE10 | Admin nativo para usuários permissões planos e registros | /admin/ do backend            | Django Admin | Interface distinta do painel React                                         |         |

**Operação e recursos remanescentes**

| ID    | Funcionalidade                                                    | Onde                                | Situação          | Observação                                                                     | Decisão |
| ----- | ----------------------------------------------------------------- | ----------------------------------- | ----------------- | ------------------------------------------------------------------------------ | ------- |
| TEC01 | Banco compartilhado Neon para site admin e coletores              | Backend e workers                   | Servidor          | Dados não são transferidos apenas pelo envio do código ao GitHub               |         |
| TEC02 | Coleta de JSON autorizado e HTML com curl_cffi                    | Backend Sofascore                   | Servidor          | Depende de disponibilidade e bloqueios da fonte                                |         |
| TEC03 | Importação específica de calendário resultados e regras oficiais  | Comandos Premier League             | Servidor          | Fluxo específico da edição configurada não de todos os campeonatos             |         |
| TEC04 | Persistir imagens e servir escudos e fotos                        | Backend catálogo                    | Servidor          | Inclui restauração e comandos de download                                      |         |
| TEC05 | Cache compartilhado de dados e probabilidades                     | Backend e Neon                      | Servidor          | Invalidação por entradas versão placares e tempo ao vivo                       |         |
| TEC06 | API documentada por Swagger ReDoc e OpenAPI                       | /api/docs /api/redoc /api/schema    | Backend           | Ferramentas de integração                                                      |         |
| TEC07 | Cadastro de casas de apostas mercados cotações e oportunidades    | /api/odds e Django Admin            | Somente backend   | Remanescente não usado pela página atual de Probabilidades                     |         |
| TEC08 | Calculadoras EV Kelly retirada de margem e backtest               | /api/calculators                    | Somente backend   | Não estão na página atual Minhas Ferramentas                                   |         |
| TEC09 | Diário de apostas estratégias e apostas simuladas                 | /api/calculators e Django Admin     | Somente backend   | Modelos e APIs remanescentes sem tela pública atual                            |         |
| TEC10 | Configurações versões perfis de calibração e mapeamentos do motor | Django Admin e backend predictions  | Backend           | Existência do cadastro não comprova calibração histórica executada             |         |
| TEC11 | Configurações gerais e flags de funcionalidades                   | API accounts e Django Admin         | Backend           | Algumas chaves são consumidas no site e outras não têm efeito global conectado |         |
| TEC12 | Scraper antigo Node Playwright e tela antiga de coleta automática | scraper e AdminColetaAutomatica.tsx | Fora da navegação | Não constituem o fluxo atual do painel Sofascore                               |         |
