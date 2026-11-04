# Liga gratuita e Estúdio Premium — 04/11/2026

## Funcionalidades

- `/estudio`: comparação de até quatro times ou jogadores, métricas publicadas, médias, totais e tamanho de amostra. Filtros de campeonato, temporada, datas, mando, adversário, últimos jogos, posição/minutos para jogadores e tempo de jogo para times.
- Série por partida e média móvel com janela configurável. Ausência de estatística não vira zero.
- Painéis pessoais com perfis favoritos e filtros; até 50 por conta.
- Cenários de placar final dos jogos restantes: tabela hipotética e probabilidades pelo motor do campeonato, com suas regras e ajustes. Os jogos e o cache oficial não são alterados. Gols confirmados ao vivo não podem ser reduzidos num cenário final.
- Relatório próprio em CSV e HTML imprimível, com filtros, data e amostra. Para PDF, abrir o HTML e escolher imprimir/salvar PDF no navegador.
- Até 20 acompanhamentos: escalação, encerramento ou média de uma métrica cruzando um limite. Avisos internos, sem mensagens externas. O primeiro processamento estabelece a referência, sem disparar históricos. Métricas usam os últimos 20 jogos e amostra mínima configurável; transições são deduplicadas.
- Artigos Premium com resumo público e corpo/dados protegidos no servidor, inclusive pela URL editorial. Marcação no formulário de conteúdo e no Django admin.
- Comunidade → Liga; preparação em Admin → Liga → Rodadas gratuitas. Mesmos jogos para todos, palpites privados até cada início, pontuação 3/5 após confirmação. Premium não participa da fórmula nem do acesso.
- Temporadas mensais, classificação da rodada/mês/grupo, divisão atual, histórico, títulos, promoção e rebaixamento. Empates compartilham posição/título; a faixa empatada precisa caber inteira na zona para haver movimentação. Se atravessar o corte, mantém a divisão. Sem sorteio.
- Conferência pelos workers e fechamento do mês após todos os jogos publicados terem resultado final ou cancelamento confirmado. Adiamentos pendentes mantêm o mês aberto. Admin também pode conferir e fechar. Nenhuma carteira ou premiação econômica é movimentada, mesmo se o código legado retornar futuramente.

## Enquadramento e limite da verificação

A [MP 1.394/2026, art. 3º](https://www2.camara.leg.br/legin/fed/medpro/2026/medidaprovisoria-1394-25-setembro-2026-800020-publicacaooriginal-181483-pe.html) caracteriza a aposta de quota fixa pelo valor colocado em risco e prêmio por multiplicador. A implementação não recebe apostas, valores em risco, fichas, resgates ou prêmios econômicos. O Premium vende análise e conteúdo, sem vantagem nas regras da Liga. Essa separação técnica **não constitui aprovação jurídica** do produto.

A [orientação da SPA sobre promoção comercial](https://www.gov.br/fazenda/pt-br/composicao/orgaos/secretaria-de-premios-e-apostas/promocao-comercial/promocao-comercial) trata também de distribuição gratuita de prêmios como propaganda. A Liga foi liberada por solicitação expressa do proprietário em 04/11/2026, sem exigência de referência de parecer para ativação. Essa decisão operacional não representa certificação jurídica. O formato continua gratuito e honorífico; as regras de assinatura e participação permanecem separadas.

## Deploy no Railway / Neon

1. Publicar backend e frontend juntos. As tabelas novas usam a conexão Neon existente.
2. Aplicar `python manage.py migrate --noinput` (o Procfile web já executa). Migrações: Liga `0008`, conteúdo `0004`, Studio `0001`, billing `0003`. São adicionados oito benefícios ao plano `premium`, sem alterar preços, Stripe, assinaturas ou recursos históricos.
3. Reiniciar web e workers `run_live_scores_worker` e `run_sofascore_worker`. Ambos conferem a Liga e alertas; operações idempotentes. Alternativa independente: `python manage.py run_sports_features_worker`; verificação pontual: adicionar `--once`.
4. Premium usa validade da assinatura e benefícios habilitados em PlanFeature; staff tem prévia administrativa. Assinatura expirada não libera acesso. Apostas antigas continuam desativadas pelas flags existentes.
5. **Liga habilitada por padrão:** `HONOR_LEAGUE_ENABLED=True`. Se houver uma variável antiga com valor `False` no Railway, alterar para `True` e reiniciar o serviço. `HONOR_LEAGUE_REVIEW_REFERENCE` deixou de ser usada. `False` continua disponível para suspender a Liga. Recursos Premium permanecem vinculados à assinatura e aos benefícios do plano; não houve liberação gratuita de recursos pagos.

Não foram aplicadas migrações no Neon nem alteradas variáveis de produção nesta implementação. Sem worker ativo, avisos e conferência automática não avançam. Estatísticas continuam dependendo dos dados coletados; os recursos não criam métricas ausentes nem eliminam bloqueios da fonte.

## Validação

Testes isolados usam SQLite em memória (`config.test_settings`), sem modificar Neon. Incluem acesso/expiração, privacidade, relatórios, pontuação idempotente/correções, encerramento sem moedas, rascunhos, prazos e cenários isolados. `scraper/preview_studio_features.mjs` verifica os fluxos no navegador com API simulada, sem chamadas de produção.

Resultado: 231 testes do backend aprovados; build TypeScript/Vite aprovado; verificações de navegador do Estúdio/Liga e dos módulos arquivados aprovadas. As migrações estão sincronizadas com os models (`makemigrations --check --dry-run`).
