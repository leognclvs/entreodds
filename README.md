# EntreOdds

**EntreOdds** é uma plataforma de conteúdo editorial e estatística de futebol: catálogo de campeonatos/times/jogadores/partidas, um **motor de previsão** próprio que calcula **probabilidades** (sem odds, sem casas de apostas), palpites públicos sem dinheiro, bolões entre amigos em fichas virtuais, uma "Liga" territorial com promoção/rebaixamento geográfico, gamificação (XP, reputação, ranking), loja com moeda virtual e assinatura Premium.

> **Sem apostas.** O produto trabalha apenas com probabilidades estatísticas e pontos virtuais. Não há comparação de odds, cálculo de EV/Kelly, diário de apostas nem simulador de stake. O EntreOdds não é uma casa de apostas.

Este repositório é o monorepo do projeto: backend e frontend. A integração atual cobre **somente Premier League 2026/27**, usando HTML público do Sofascore com curl_cffi, PDFs oficiais e um CSV público de resultados, sem acessar APIs esportivas, e grava os dados disponíveis no banco (Postgres no **Neon**). Veja a [operação e os limites de cobertura](backend-eo/apps/sofascore/README.md).

```
2.8 EntreOdds/
├── backend-eo/    API em Django + Django REST Framework (Postgres/Neon; SQLite no dev local)
├── frontend-eo/   Site em React + TypeScript + Vite
└── scraper/       Legado (Node/Playwright) — não faz parte do fluxo atual
```

---

## O produto

### Editorial

Notícias, análises e prévias de jogo escritas por uma equipe editorial, organizadas por categoria e competição, com destaque para artigos em alta na home.

### Estatísticas

Campeonatos, times, jogadores e partidas do Sofascore, com estatísticas por jogo (posse, finalizações, xG, escanteios, faltas, cartões, passes...) e por jogador:

- **Classificação** com zonas de classificação/rebaixamento e desempate.
- **Fase de grupos + mata-mata**, **artilharia**, páginas de **time**, **jogador** e **partida** (escalações, eventos, confronto direto).
- **Simulador de tabela**: preenche placares hipotéticos e vê a classificação projetada em tempo real.

### Probabilidades

- Página **/probabilidades**: próximas partidas de cada campeonato com a chance de vitória do mandante, do empate e do visitante.
- **Motor de previsão** estatístico (distribuição de Poisson sobre a força ofensiva/defensiva de cada time) que gera probabilidades para ~30 mercados por partida (resultado, Ambos Marcam, Over/Under de gols, escanteios, cartões...). Aparecem na aba "Previsões" de cada partida.
- Probabilidades são uma leitura estatística, não garantia de resultado.

### Comunidade

- **Palpites públicos** em partidas reais. Acertar um resultado improvável vale mais pontos (pontos ∝ 1 ÷ probabilidade). A resolução alimenta reputação (acerto, dificuldade dos palpites, consistência, tempo de casa, desempenho recente), XP, nível e sequências.
- **Ranking** por período, campeonato ou país, além do geral por carreira.
- **Seguir, comentar, notificações**, feed de atividades e sugestão de "quem seguir".
- **Bolões**: salas com fichas virtuais sobre partidas reais; as probabilidades vêm do motor de previsão. Acertando, a pontuação é fichas × (1 ÷ probabilidade).
- **Liga**: pirâmide de divisões territoriais (bairro → cidade → regional → estadual → nacional); sobe/desce por temporada pontuando com os palpites públicos. Bots preenchem grupos com poucos participantes reais.

### Economia e assinatura

Moeda virtual ("Tackle") ganha por conquistas, palpites, bolões e recompensas, trocável numa loja de produtos digitais. Assinatura Premium via Stripe (recorrente e pagamento único), com webhooks para os dois fluxos.

### Painel administrativo

Além do Django Admin, o site tem o painel `/admin` (React): conteúdo editorial, ligas rastreadas do Sofascore, motor de previsão, central de análises (consultas, comparador, padrões, ferramentas estatísticas), loja/economia, bolões, ranking e operação da Liga.

---

## Arquitetura

- **`backend-eo/`** — Django + DRF, JWT (login por email), 13+ apps de domínio que se comunicam por sinais do Django. Ver [`backend-eo/README.md`](backend-eo/README.md).
- **`frontend-eo/`** — React + TypeScript + Vite + TanStack Query + Tailwind.
- **Dados esportivos** — `apps.sofascore` preserva o HTML estruturado em `ApiCache` e projeta os dados disponíveis nas tabelas do Catálogo Esportivo. O admin controla campeonatos, temporadas e a fila `SyncRun`; um worker separado executa a coleta. Para conectar caches anteriores, execute `python manage.py project_sofascore_catalog`. A cobertura depende do HTML e pode ser parcial.
- **Banco** — Postgres no **Neon**, compartilhado pelo site e pelos coletores. `NEON_DATABASE_URL` tem prioridade; `DATABASE_URL` só é aceita se também apontar ao Neon. SQLite é usado apenas nos testes isolados.

### Como os dados chegam ao banco

```
Sofascore ──(sync_sofascore)──> ApiCache (Neon) ──> API Django ──> Site
```

1. O catálogo está restrito à Premier League 2026/27 (20 participantes e 380 jogos).
2. Controle os registros em `/admin/catalogo`, as partidas em `/admin/partidas` e a atualização em `/admin/sofascore`. Outros campeonatos dependem de autorização explícita.
3. Inicie `python manage.py run_sofascore_worker` em um serviço separado no servidor, com o mesmo banco do backend. O Procfile sozinho não habilita esse serviço no Railway.
4. Use `SOFASCORE_OFFLINE=True` (padrão) para as telas lerem **só do banco**. Acompanhe progresso, falhas e cobertura no admin. Partidas encerradas são atualizadas e revisadas novamente após 24 horas.

> Sem API, não é possível garantir todos os dados nem históricos completos. A integração recusa misturar temporadas, informa recursos indisponíveis e interrompe o job em HTTP 403/429.

---

## Rodando localmente

Cada subprojeto tem seu próprio `.env.example` — copie para `.env` (ou `.env.local` no frontend) e preencha antes de rodar.

```bash
# Backend
cd backend-eo
python -m venv venv && venv\Scripts\activate   # (ou source venv/bin/activate no Linux/Mac)
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser               # login por email
python manage.py runserver

# Frontend
cd frontend-eo
npm install
npm run dev
```

### Usando o Neon

1. No painel do Neon, copie a *connection string* do projeto (com `sslmode=require`).
2. Coloque em `backend-eo/.env`: `NEON_DATABASE_URL=postgresql://usuario:senha@ep-xxxx-pooler.<regiao>.aws.neon.tech/neondb?sslmode=require`. Use o mesmo valor nas Variables dos serviços web e worker do Railway.
3. `python manage.py migrate` para criar as tabelas no Neon e `python manage.py sync_sofascore` para popular.

O `.env` está no `.gitignore` — nunca commite a string de conexão.

Detalhes de configuração, variáveis de ambiente e como cada peça se encaixa estão nos READMEs de cada pasta.
