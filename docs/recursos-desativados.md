# Recursos preservados e desativados

Em 4 de novembro de 2026, por solicitação do proprietário, os recursos abaixo foram retirados da operação, mantendo os arquivos, modelos e registros existentes.

- Bolões, inscrições pagas, fichas e seus palpites.
- Palpites públicos com stake, multiplicador, lucro e retorno.
- Carteira, gastos, concessões e premiações em Tackle.
- Prêmios de ranking, bolões e Liga.
- Benefícios de planos e produtos que liberam esses recursos.
- APIs antigas de casas de apostas, cotações, oportunidades, EV/Kelly, diário, estratégias, backtest e apostas simuladas.
- Exposição dos gráficos financeiros dos palpites nos perfis e da coluna ROI no ranking.

Nenhuma migração de exclusão foi criada. Saldos, produtos, planos, regras de premiação, bolões e históricos permanecem no banco. Pedidos e assinaturas existentes não foram cancelados por esta alteração.

**Funcionamento dos bloqueios**

- O backend usa `LEGACY_GAME_FEATURES_ENABLED=False` por padrão. Middleware bloqueia os caminhos correspondentes para visitantes, usuários e administradores, incluindo URLs antigas e sufixos de formato.
- Os serviços de movimentação de Tackle, palpites e bolões também têm bloqueio próprio. Os receivers de prêmios não creditam valores com o módulo desativado. O fechamento de uma temporada da Liga mantém o processamento honorífico, sem concessão de recompensas econômicas.
- O frontend usa `VITE_LEGACY_GAME_FEATURES_ENABLED=false` por padrão. As telas, links, abas e botões são ocultados, e as rotas de bolões mostram a página de endereço indisponível. Os componentes continuam no repositório.
- A loja continua oferecendo os produtos comuns com pagamento real. Produtos de acesso a bolão e produtos exclusivamente em Tackle deixam de ser listados. O checkout e a concessão de acesso a bolão são bloqueados também no serviço.
- O Premium para recursos esportivos continua disponível. Os benefícios antigos ficam preservados no cadastro, mas são filtrados da apresentação e negados pela verificação de permissões.
- O Django Admin oculta os modelos dos módulos desativados e os campos de compra em Tackle ou acesso a bolões nos produtos.

**Conteúdo promocional**

O rodapé não apresenta mais convite para apostar. Há validação de chamadas explícitas e links conhecidos de apostas em comentários, perfis e cadastro editorial. Comentários e artigos promocionais identificados deixam de aparecer na leitura pública, sem exclusão dos registros. Links desse tipo e biografias promocionais são omitidos dos perfis públicos.

O filtro não identifica toda publicidade disfarçada, links encurtados ou novos domínios. A moderação editorial e da comunidade continua necessária. Esta configuração técnica não equivale a uma certificação jurídica.

**Reativação futura**

Após revisar o escopo pretendido, as regras e os dados históricos, é possível restaurar a operação configurando `LEGACY_GAME_FEATURES_ENABLED=true` no backend e nos workers e `VITE_LEGACY_GAME_FEATURES_ENABLED=true` no build do frontend. Reinicie os processos e reconstrua o frontend. As duas configurações são necessárias para liberar a interface e os serviços. As regras de conteúdo promocional são independentes e não são liberadas por esse interruptor.

Pontos centrais: `backend-eo/apps/core/product_features.py`, `backend-eo/apps/core/middleware.py` e `frontend-eo/src/config/productFeatures.ts`.

**Validação**

Os testes de bloqueio usam banco SQLite isolado e cobrem usuários anônimos e staff, chamadas diretas aos serviços, receivers de prêmios, preservação de saldo e produtos, benefícios dos planos e reativação por configuração. Nenhuma consulta ou alteração no Neon é necessária para esses testes.
