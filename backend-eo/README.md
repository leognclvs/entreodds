# Backend EntreOdds

API completa da plataforma EntreOdds, construída em **Django + Django REST
Framework**, com **SQLite** em desenvolvimento e **PostgreSQL (Neon)** em
produção (veja [3.4 Sofascore e Neon](#34-dados-do-sofascore-e-banco-no-neon) e
[Deploy (Railway)](#9-deploy-railway)).

> **Atualização — de odds para probabilidades.** O produto não trabalha mais
> com odds nem casas de apostas: a interface mostra só probabilidades
> (motor de previsão) e pontos virtuais. Os apps `odds` e `calculators` (e
> as seções de fórmulas de EV/Kelly abaixo) continuam no código por
> compatibilidade, mas não têm mais tela. Internamente, o "multiplicador"
> usado nos pontos de palpites/bolões é 1 ÷ probabilidade. Os dados
> esportivos vêm do **Sofascore** (`apps.sofascore`), não mais da SportMonks.

Este documento é a porta de entrada: explica o que o projeto é, como rodar,
como cada parte encaixa, e a matemática por trás das calculadoras e do motor
de previsão. Cada arquivo do código-fonte também está comentado
extensivamente — a ideia é que dê para entender o "porquê" de cada decisão
lendo só o código, e usar este README para ter a visão geral antes de mergulhar.

---

## 1. O que é o EntreOdds

O EntreOdds é uma plataforma de conteúdo e estatística de futebol: catálogo
de campeonatos/times/partidas (dados do Sofascore), um motor de previsão
estatístico próprio que gera probabilidades, palpites públicos, bolões
entre amigos, um sistema de "Liga" geográfica com promoção/rebaixamento
territorial (bairro → cidade → regional → estadual → nacional),
gamificação (XP, níveis, reputação, ranking), uma loja com moeda virtual
("Tackle") e assinatura Premium via Stripe.

Este backend é uma **reconstrução em Django** de um projeto anterior feito
em React + Supabase (Postgres). O modelo de dados e as regras de negócio
foram portados com fidelidade (inclusive as fórmulas matemáticas, linha a
linha), mas a arquitetura de código é idiomaticamente Django — não é uma
tradução mecânica de SQL para Python.

---

## 2. Arquitetura

### 2.1 Apps e suas responsabilidades

O projeto é dividido em **13 apps Django**, cada um dono de um pedaço do
domínio. A ordem abaixo é a ordem de dependência (um app só depende dos que
vêm antes dele nesta lista):

| App | Responsabilidade |
|---|---|
| `geo` | Hierarquia geográfica administrativa (país→estado→regional→cidade→bairro) — a base territorial da Liga. |
| `accounts` | Usuário customizado (login por email), perfil público, convites de cadastro fechado, configuração global do site. |
| `content` | Editorial do site: autores e artigos. |
| `catalog` | O catálogo esportivo: competições, times, jogadores, temporadas, partidas e todas as estatísticas coletadas. |
| `sofascore` | Download dos dados do Sofascore para o banco (`ApiCache`), ligas rastreadas, leitura/transformação para o frontend e previsões a partir desses dados. |
| `odds` | (legado, sem tela) Casas de apostas, catálogo de mercados/seleções, odds históricas, oportunidades de valor. |
| `calculators` | As fórmulas de apostas de valor (`formulas.py`) + diário de apostas, simulador de estratégia, apostas simuladas e palpites públicos. |
| `predictions` | O motor de previsão estatístico (Poisson + geração de ~30 mercados) e sua configuração/calibração. |
| `social` | Gamificação (XP/nível/reputação/conquistas), feed de atividades, seguir/bloquear, notificações, comentários. |
| `boloes` | Bolões (pools de apostas em fichas virtuais) sobre partidas reais, com múltiplos mercados por partida. |
| `liga` | O sistema de "Liga" geográfica: divisões, temporadas, grupos, promoção/rebaixamento, títulos e recompensas. |
| `billing` | Planos/assinatura Premium, loja, moeda virtual Tackle, os dois fluxos de pagamento Stripe. |
| `analytics` | Ferramentas internas: consultas salvas, checklist pré-aposta, alertas, notas de partida. |
| `core` | (não é bem um "app" — não tem models) Classes de permissão reaproveitadas por todos os outros apps. |

### 2.2 Como os apps se comunicam entre si: sinais, não imports diretos

Muita regra de negócio no projeto original vivia em funções SQL que faziam
VÁRIAS coisas de domínios diferentes numa tacada só (ex.: resolver um
palpite público dava XP ao usuário **e** recalculava a reputação **e**
somava pontos na Liga, tudo dentro da mesma função `resolve_public_prediction`).

Reproduzir isso como um `apps.calculators` que importa `apps.social` e
`apps.liga` diretamente criaria uma bagunça de dependências (um app "de
calculadora" precisando conhecer gamificação e ligas territoriais). Em vez
disso, usamos **sinais do Django** (`django.dispatch.Signal`):

```
apps.calculators dispara "public_prediction_resolved"
        │
        ├──> apps.social ouve e dá XP + recalcula reputação
        └──> apps.liga ouve e soma pontos no grupo da Liga

apps.boloes dispara "bolao_finalized"
        └──> apps.billing ouve e distribui os prêmios em Tackle

apps.liga dispara "liga_temporada_finalizada"
        └──> apps.billing ouve e distribui as recompensas em Tackle
```

Quem **dispara** o sinal (`calculators`, `boloes`, `liga`) não sabe nem
precisa saber quem está ouvindo — a dependência flui na direção contrária
(quem ouve é que importa o sinal de quem dispara), o que é o sentido
"natural": `social`/`liga`/`billing` são conceitos de mais alto nível que
`calculators`/`boloes`.

### 2.3 Camada de serviço (`services.py`)

Toda regra de negócio "não trivial" (validações que envolvem mais de um
model, transações que precisam ser atômicas, cálculos com várias etapas)
mora num arquivo `services.py` dentro do app, não dentro das views nem dos
models. As views ficam finas (só traduzem HTTP ↔ chamada de serviço); os
models ficam focados em estrutura de dados. Isso replica o papel que as
funções `SECURITY DEFINER` do Postgres tinham no projeto original — a
diferença é que aqui a lógica é Python testável, não SQL embutido em uma
migration.

### 2.4 Padrão de permissões

Réplica do padrão de RLS (Row Level Security) do banco original, mas
aplicado na camada de aplicação via classes de permissão do DRF
(`apps/core/permissions.py`):

- **`IsStaffOrReadOnly`**: leitura pública, escrita só para staff. É o
  padrão da maioria do catálogo esportivo (times, competições, partidas...).
- **`IsOwnerOrStaff`**: leitura pública, escrita só do dono do registro (ou
  staff). Usado em conteúdo pessoal (diário de apostas, simulações).
- **`IsAuthenticatedReadStaffWrite`**: nem a leitura é pública — precisa
  estar logado para ler, e só staff escreve. Usado em ferramentas internas.
- **`IsStaffOnly`**: nada é público, nem leitura.

`is_admin()` do projeto original (que consultava uma tabela `admins`) virou
simplesmente `request.user.is_staff` — o conceito nativo do Django. Ver a
seção [Decisões de design](#7-decisões-de-design-e-por-quê) para o porquê.

### 2.5 O painel administrativo (`/admin/`)

O visual do Django Admin foi trocado pelo **[Django Unfold](https://unfoldadmin.com)**
(`config/settings.py`, chave `UNFOLD`) — um tema moderno baseado em Tailwind
CSS, com **alternador de tema claro/escuro** nativo (botão no topo da
página, sem configuração extra) e cor de destaque em verde-esmeralda (a
mesma usada como padrão nas zonas de classificação da tabela do catálogo,
para manter uma identidade visual única entre o admin e o produto).

Nada na ESTRUTURA do admin mudou — continua sendo o CRUD automático do
Django em cima de cada `ModelAdmin` já registrado (`admin.py` de cada app);
o Unfold só troca templates/CSS por um visual atual, e permite algumas
customizações extras usadas aqui:

- **Navegação lateral customizada** (`config/admin_nav.py`): em vez da
  lista automática do Django (agrupada pelo nome técnico de cada app
  Python, ex. "boloes"), o menu é agrupado por domínio de negócio ("Catálogo
  Esportivo", "Liga Geográfica", "Cobrança e Loja"...), cada grupo com um
  ícone (conjunto Material Symbols do Google) — útil num projeto com ~75
  tabelas espalhadas em 13 apps, onde a navegação "crua" ficaria confusa.
- **Busca global (Cmd/Ctrl+K)**: encontra qualquer registro de qualquer
  model registrado no admin, não só os da tela atual.
- **Formulário de usuário corrigido** (`apps/accounts/forms.py`): os
  formulários padrão de "criar/editar usuário" do Django (e as versões
  restilizadas do Unfold) têm um campo `username` hardcoded no código-fonte
  — como nosso `User` usa email como login e não tem esse campo, o
  formulário padrão quebraria com `FieldError`. Corrigido sobrescrevendo só
  o `Meta.fields` desses formulários.

---

## 3. Como rodar localmente

### 3.1 Pré-requisitos

- Python 3.11+ (testado com 3.14)

### 3.2 Passo a passo

```bash
# 1. Crie e ative um ambiente virtual
python -m venv venv
venv\Scripts\activate          # Windows
source venv/bin/activate       # Linux/macOS

# 2. Instale as dependências
pip install -r requirements.txt

# 3. Copie o arquivo de variáveis de ambiente e ajuste se precisar
#    (os valores padrão já funcionam para desenvolvimento local)
copy .env.example .env         # Windows
cp .env.example .env           # Linux/macOS

# 4. Aplique as migrações (cria o db.sqlite3 e já popula dados iniciais:
#    casas de apostas, catálogo de mercados, conquistas, planos)
python manage.py migrate

# 5. Crie um superusuário (para acessar /admin/ e ter is_staff=True)
python manage.py createsuperuser

# 6. Suba o servidor de desenvolvimento
python manage.py runserver
```

Com o servidor rodando, acesse:

- **`/admin/`** — painel administrativo do Django (CRUD visual de tudo).
- **`/api/docs/`** — documentação interativa Swagger (gerada automaticamente
  a partir do código pelo `drf-spectacular` — testa qualquer endpoint direto
  do navegador).
- **`/api/redoc/`** — a mesma documentação, em formato de leitura (ReDoc).
- Qualquer endpoint da API (ex.: `/api/catalog/teams/`) também tem uma
  **browsable API** própria do DRF — abra no navegador para ver uma
  interface HTML navegável, sem precisar do Swagger.

### 3.3 Estrutura de pastas

```
backend-eo/
  manage.py
  requirements.txt
  .env.example
  db.sqlite3            (criado no passo 4, ignorado pelo git)
  config/                # configuração do projeto (settings, urls raiz)
  apps/
    core/                # permissões reutilizadas — sem models
    geo/ accounts/ content/ catalog/ odds/ calculators/
    predictions/ social/ boloes/ liga/ billing/ analytics/
      __init__.py
      apps.py            # configuração do app
      models.py          # estrutura dos dados
      serializers.py      # conversão model <-> JSON
      views.py            # endpoints (ViewSets/APIViews)
      urls.py             # rotas deste app
      admin.py            # registro no /admin/
      services.py          # regras de negócio (quando existir)
      signals.py            # comunicação entre apps (quando existir)
      migrations/
```

---

### 3.4 Dados do Sofascore e banco no Neon

A integração usa `curl_cffi` para ler somente HTML público do Sofascore,
sem acessar APIs nem executar JavaScript. O conteúdo estruturado é preservado
em `ApiCache`; a transformação para o frontend acontece na leitura.
O escopo atual é somente Premier League 2026/27. O admin acompanha a fila,
o progresso e os recursos indisponíveis. Veja o [guia operacional e os limites
verificados](apps/sofascore/README.md).

Os dados coletados também são projetados no Catálogo Esportivo (times,
jogadores, competições, temporadas, partidas e dados relacionados disponíveis).
Para preencher o catálogo com caches anteriores, após aplicar as migrations,
execute `python manage.py project_sofascore_catalog`. O comando não faz chamadas
ao Sofascore e pode ser repetido sem duplicar registros. Reinicie o worker ao
atualizar o código.

**Banco (Neon).** Defina `NEON_DATABASE_URL` no `.env` e nos serviços do Railway:

```
NEON_DATABASE_URL=postgresql://usuario:senha@ep-xxxx-pooler.<regiao>.aws.neon.tech/neondb?sslmode=require
```

`config/settings.py` já ativa `conn_health_checks` (o Neon suspende conexões
ociosas) e desliga cursores no servidor (incompatíveis com o pooler). Depois
rode `python manage.py migrate`. Confirme o banco com
`python manage.py verify_neon_database`, que mostra o provedor e os totais sem
expor credenciais. A troca de conexão não migra registros que existam apenas
em outros bancos. Os dados coletados já presentes no Neon ficam disponíveis
para o site assim que o Railway usar a mesma NEON_DATABASE_URL.

**Download dos dados.**

```bash
python manage.py run_sofascore_worker             # serviço separado no servidor
python manage.py run_sofascore_worker --once      # alternativa para cron
python manage.py sync_sofascore --league <slug>   # execução manual
python manage.py sync_sofascore --enqueue-only    # apenas coloca na fila
python manage.py sync_sofascore --force           # revisita jogos consolidados
```

O worker usa o mesmo banco do serviço web. A linha `worker` do Procfile não
cria um serviço Railway automaticamente: configure-o com o Start Command
`python manage.py run_sofascore_worker`. O intervalo padrão por temporada é
15 minutos, configurável no admin. Jogos identificados como encerrados têm
seu cabeçalho atualizado e uma revisão adicional pelo menos 24 horas depois.

O calendário integral vem dos PDFs oficiais e os resultados do CSV público.
Recursos avançados ausentes do HTML permanecem indisponíveis; não se coletam outras temporadas. Dados ausentes
são informados no admin; falhas preservam o cache anterior. HTTP 403/429
interrompe o job sem contorno de desafios. Os scripts legados de exportação
por API não fazem parte desta integração.

**Modo só-banco.** Com `SOFASCORE_OFFLINE=True` o site nunca chama o Sofascore:
serve o que foi gravado (sem olhar o TTL) e responde 502 "dado ainda não
sincronizado" para o que faltar. `True` é o padrão. Com `False`, as telas
podem buscar HTML quando o dado passa do TTL (`client.TTL`); APIs continuam
desabilitadas.

---

## 4. Autenticação

Autenticação via **JWT** (JSON Web Token), usando
`djangorestframework-simplejwt`.

```
POST /api/auth/token/            {"email": "...", "password": "..."}
     → {"access": "...", "refresh": "..."}

POST /api/auth/token/refresh/    {"refresh": "..."}
     → {"access": "..."}         (novo access token, sem repetir a senha)

POST /api/auth/token/verify/     {"token": "..."}
     → 200 OK (válido) ou 401 (inválido/expirado)
```

Nas requisições autenticadas, envie o `access` token no cabeçalho:

```
Authorization: Bearer <access_token>
```

- `access` expira em **30 minutos**.
- `refresh` expira em **7 dias**, e é **rotacionado**: cada uso gera um novo
  refresh token e invalida o anterior (proteção contra reuso de um token
  vazado).
- Cadastro de usuário novo: `POST /api/accounts/register/` (não usa o
  endpoint de token — cria a conta primeiro, depois o cliente faz login
  normalmente).

---

## 5. Tour pelos apps (principais endpoints)

Cada app expõe seus recursos em `/api/<nome-do-app>/...`. Alguns destaques
(a lista completa e sempre atualizada está em `/api/docs/`):

- **`accounts`**: `register/`, `me/`, `profiles/`, `site-config/`
- **`catalog`**: `teams/`, `players/`, `competitions/`, `matches/`, `seasons/`
- **`odds`**: `bookmakers/`, `markets/`, `betting-opportunities/`
- **`calculators`**: `valor/` (calculadora EV/Kelly sem estado), `devig/`,
  `bet-journal/`, `public-predictions/`
- **`predictions`**: `settings/`, `gerar-mercados/` (motor de previsão
  completo), `prediction-log/`
- **`social`**: `ranking/`, `stats/`, `relations/` (seguir/bloquear), `comments/`
- **`boloes`**: `boloes/`, `boloes/{id}/entrar/`, `predictions/`
- **`liga`**: `temporadas/`, `grupos/`, `posicao-atual/`
- **`billing`**: `plans/`, `my-subscription/`, `my-wallet/`, `products/`
- **`analytics`**: `checklist-items/`, `alert-rules/`, `match-notes/`

---

## 6. As fórmulas explicadas

Todas as fórmulas abaixo estão implementadas (com a mesma documentação, em
mais detalhe) em `apps/calculators/formulas.py` e `apps/predictions/engine.py`.

### 6.1 Odd justa

A odd que faria uma aposta ter valor esperado exatamente zero:

```
odd_justa = 1 / probabilidade
```

Exemplo: um evento com 40% de chance tem odd justa `1 / 0.40 = 2.50`.

### 6.2 Probabilidade implícita

O caminho inverso — a probabilidade que uma odd oferecida está embutindo:

```
probabilidade_implicita = 1 / odd
```

Uma odd de 2.50 "diz" que o evento tem 40% de chance, segundo a casa.

### 6.3 Devig (remoção da margem da casa)

A soma das probabilidades implícitas de todas as seleções de um mercado
normalmente passa de 100% (ex.: 106%) — a diferença é a margem de lucro da
casa ("overround"/"vig"). Para comparar com a probabilidade real, essa
margem precisa ser removida, dividindo cada implícita pela soma de todas:

```
probabilidade_real[i] = probabilidade_implicita[i] / Σ(probabilidade_implicita)
```

Exemplo: um mercado 1X2 com implícitas 52.6% / 27.8% / 23.8% (soma 104.2%)
vira, após devig: 50.5% / 26.7% / 22.8% (soma 100%).

### 6.4 Valor Esperado (EV)

Quanto se ganha ou perde, em média, por unidade apostada, repetindo a MESMA
aposta infinitas vezes:

```
EV = probabilidade × (odd − 1) − (1 − probabilidade)
```

Exemplo: `p=0.55`, `odd=2.00` → `EV = 0.55 × 1 − 0.45 = 0.10` (ganha-se, em
média, 10% da stake por aposta repetida). `EV > 0` = aposta de valor.

### 6.5 Critério de Kelly

Que fração da banca apostar para maximizar o crescimento geométrico
esperado a longo prazo (não o lucro esperado de uma aposta só):

```
fração_kelly = (odd × probabilidade − 1) / (odd − 1)      [clampado em 0-1]
```

Exemplo: `p=0.55`, `odd=2.00` → `f* = (2×0.55−1)/(2−1) = 0.10` (10% da
banca). Versões "fracionárias" (meio-Kelly, quarto-Kelly) multiplicam esse
valor por 0.5 ou 0.25, para reduzir a volatilidade.

### 6.6 Modelo de gols de Poisson (motor de previsão)

O núcleo do motor de previsão (`apps/predictions/engine.py`) modela o
número de gols de cada time como uma variável aleatória de **Poisson** — o
modelo estatístico padrão da literatura de modelagem esportiva para
"eventos raros e aproximadamente independentes num intervalo de tempo".

**Passo 1 — Força do time**: estatísticas agregadas das últimas partidas
(gols, xG, finalizações, posse...) viram um índice de força ofensiva e
defensiva, normalizado contra a média da liga (1.0 = média).

**Passo 2 — Gols esperados (λ, "lambda")**: combina o ataque de um time
com a fragilidade defensiva do adversário:

```
λ_mandante = ataque_mandante × (1/defesa_visitante) × média_gols_por_time × fator_mando
λ_visitante = ataque_visitante × (1/defesa_mandante) × média_gols_por_time
```

**Passo 3 — Matriz de placares**: para cada combinação de placar possível
(0×0, 1×0, 0×1, 1×1...), calcula a probabilidade assumindo que os gols dos
dois times são Poisson independentes:

```
P(placar = h×a) = Poisson_PMF(λ_mandante, h) × Poisson_PMF(λ_visitante, a)
onde  Poisson_PMF(λ, k) = e^(−λ) × λᵏ / k!
```

**Passo 4 — Geração de mercados**: cada mercado (1X2, Over/Under, Ambos
Marcam, Handicap Asiático, Escanteios, Cartões...) é calculado somando as
fatias certas dessa matriz. Ex.: `P(mais de 2.5 gols)` é a soma de todas as
células da matriz onde `h + a > 2.5`.

O motor gera **~30 mercados diferentes** de uma vez, todos a partir da
mesma matriz de placares (mais duas outras distribuições de Poisson
independentes para escanteios/cartões/finalizações, que não vêm do placar).

Teste ao vivo: `POST /api/predictions/gerar-mercados/` (endpoint público,
não precisa de dados reais — aceita estatísticas hipotéticas dos dois times
e devolve os ~30 mercados com probabilidade e odd justa).

### 6.7 XP e nível

```
xp_necessario(nível) = 25×nível² + 75×nível
```

Curva quadrática: cada nível fica proporcionalmente mais caro (nível 2
exige 250 XP; nível 10 exige 3250 XP). Para descobrir o nível a partir do
XP acumulado, a fórmula é invertida com Bhaskara:

```
nível = floor((−75 + √(75² + 100×xp)) / 50)
```

### 6.8 Reputação

Média ponderada de 5 sub-notas (ROI, odds médias, consistência, tempo de
casa, desempenho recente — cada uma normalizada para 0-100), multiplicada
por um "fator de amortecimento" que impede um usuário com poucos palpites
resolvidos de ter reputação alta só por sorte de amostra pequena:

```
reputação = média_ponderada × min(1, total_palpites_resolvidos / 20)
```

A fórmula completa, com o racional de cada sub-nota, está documentada em
`apps/social/services.recalculate_user_stats`.

---

## 7. Decisões de design e por quê

- **UUID como chave primária** em todos os models de domínio, em vez do
  inteiro auto-incremento padrão do Django — replica a convenção do banco
  original (Postgres/Supabase) e evita expor "quantos registros existem"
  via IDs sequenciais numa API pública.
- **`is_staff` no lugar da tabela `admins`**: o projeto original tinha uma
  tabela separada de administradores + uma função `is_admin()`. Usamos o
  conceito nativo do Django em vez disso — mais idiomático, uma fonte de
  verdade a menos para manter sincronizada.
- **Usuário sem campo `username`**: `accounts.User` autentica só por email
  (`USERNAME_FIELD = "email"`); o "nome de usuário público" (para URLs de
  perfil, @menções) vive em `accounts.Profile.username`, gerado
  automaticamente a partir do nome no cadastro.
- **Campos de "lista" como `JSONField`**: onde o schema original usava
  `text[]` (array nativo do Postgres), usamos `JSONField` guardando uma
  lista de strings — funciona identicamente em SQLite, Postgres ou
  qualquer banco suportado pelo Django, sem depender de um recurso
  específico do Postgres.
- **Comunicação entre apps via sinais** (`django.dispatch.Signal`), não
  imports diretos — ver [seção 2.2](#22-como-os-apps-se-comunicam-entre-si-sinais-não-imports-diretos).
- **Dois fluxos Stripe separados** (loja vs. assinatura), com webhooks e
  segredos próprios — decisão deliberada replicada do projeto original,
  para um bug em um fluxo nunca vazar para o outro.
- **`drf-spectacular`** para documentação OpenAPI/Swagger gerada
  automaticamente do código — complementa este README com uma referência
  sempre sincronizada, campo a campo.

---

## 8. O que fica para depois

Este backend cobre o modelo de dados completo (~75 tabelas do projeto
original, todas replicadas) e as regras de negócio centrais. Alguns pontos
são deliberadamente mais simples que o original, documentados no código
onde se aplicam:

- **Agregação estatística para o motor de previsão**: o motor
  (`apps/predictions/engine.py`) recebe estatísticas JÁ AGREGADAS de um
  time (`TeamAggregatedStats`) e calcula a previsão a partir delas — mas
  não inclui o pipeline que soma/agrega essas estatísticas a partir do
  histórico bruto de partidas (`apps.catalog.Match`/`PlayerMatchStat`).
  Esse pipeline (equivalente a `data-collector.ts` no projeto original) é
  uma extensão natural, uma vez que o volume real de dados coletados
  justificar o esforço.
- **Calibração automática do motor**: os models de configuração de
  calibração (`CalibrationProfile`, `CalibrationScopeConfig`,
  `CalibrationObjectiveConfig`) existem e têm CRUD completo, mas o
  algoritmo que testa candidatos de configuração e escolhe o melhor (Brier
  Score, log-loss, etc.) não foi portado — é uma ferramenta de análise
  offline, não uma dependência do motor em produção.
- **Movimentação diária da Liga**: o processamento de fim de temporada
  (promoção/rebaixamento/títulos/recompensas) está completo e funcional
  (`apps.liga.services.processar_fim_temporada`, exposto também como
  comando `python manage.py processar_fim_temporada_liga`). Rodar esse
  comando automaticamente no horário configurado
  (`LigaConfigGlobal.horario_movimentacao_diaria`) requer um agendador —
  **Celery beat** ou um cron do sistema operacional chamando o comando
  todo dia são as duas formas mais simples de conectar isso.
- **Chaves Stripe reais**: os endpoints de checkout/webhook estão prontos e
  funcionais, mas só operam de verdade com `STRIPE_SECRET_KEY` e os
  segredos de webhook configurados no `.env` (ver `.env.example`).
- **O scraper** (coleta automática de partidas/estatísticas via Sofascore/
  Oddspedia) permanece um serviço externo (Node/Playwright, fora do escopo
  deste backend) — ele escreveria via esta mesma API REST, autenticado
  como um usuário staff, usando os endpoints normais de CRUD do catálogo.

---

## 9. Deploy (Railway)

Este backend é um servidor Django "de verdade" (SQLite/Postgres, Django
Admin, upload de mídia, autenticação por token) — **não** é adequado a
hospedagem 100% serverless (Vercel, Netlify Functions...), que roda funções
sem estado nem disco persistente entre execuções. Um PaaS com processo de
longa duração e banco gerenciado (Railway, Render, Fly.io, um VPS) é o
caminho certo. As instruções abaixo são para **Railway**, mas o mesmo
`Procfile`/`config/settings.py` funcionam em qualquer plataforma parecida.

### 9.1 O que já está pronto no código

- **`Procfile`** — roda migrations + `collectstatic` a cada deploy, depois
  sobe o Gunicorn (servidor WSGI de produção; `runserver` é só para dev).
- **`DATABASES`** usa o Neon no site, no admin e nos workers. Configure
  `NEON_DATABASE_URL`; ela tem prioridade sobre `DATABASE_URL` injetada pelo Railway.
  O fallback só aceita outro endereço Neon. SQLite é exclusivo dos testes.
- **WhiteNoise** serve os arquivos estáticos (CSS/JS do Django Admin/Unfold)
  direto do processo Django, com hash de versão e cache agressivo — sem
  precisar de um servidor de arquivos estático separado.
- `SECURE_SSL_REDIRECT`/cookies seguros se ativam sozinhos quando
  `DEBUG=False`, e `SECURE_PROXY_SSL_HEADER` já está configurado para
  funcionar atrás do proxy HTTPS do Railway.

### 9.2 Passo a passo

1. **Criar o projeto**: no Railway, "New Project" → "Deploy from GitHub repo"
   → escolha este repositório → em "Root Directory", aponte para
   `backend-eo/` (o monorepo tem 3 subprojetos, o Railway precisa saber qual
   deles é este serviço).
2. **Conectar ao Neon**: configure `NEON_DATABASE_URL` nas Variables do backend
   e do worker com a mesma conexão Neon usada na coleta. O Postgres separado
   do Railway não é usado pelo código novo. Preserve-o enquanto houver dados
   antigos a conferir; esta mudança não migra nem apaga seus registros.
3. **Configurar as variáveis de ambiente** do serviço backend (aba
   "Variables"), espelhando `.env.example`:
   - `EO_SECRET_KEY` — gere uma com
     `python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"`
   - `DEBUG=False`
   - `ALLOWED_HOSTS` — o domínio que o Railway atribuir ao serviço (ex.:
     `entreodds-backend.up.railway.app`), sem `https://` na frente.
   - `CORS_ALLOWED_ORIGINS` — a URL do frontend implantado (ex.:
     `https://entreodds.vercel.app`), **com** `https://`.
   - `STRIPE_SECRET_KEY`/`STRIPE_PUBLISHABLE_KEY`/`STRIPE_STORE_WEBHOOK_SECRET`/`STRIPE_SUBSCRIPTION_WEBHOOK_SECRET` — se for usar cobrança de verdade.
4. **Deploy** — o Railway builda e roda o `Procfile` sozinho a cada push na
   branch conectada.
5. **Criar um superusuário** (não existe ainda no banco novo): na aba
   "Shell" do serviço (ou `railway run python manage.py createsuperuser`
   com o Railway CLI), rode `python manage.py createsuperuser` uma vez.
6. **Apontar o frontend** para esta URL — defina `VITE_API_BASE_URL` (no
   projeto Vercel do `frontend-eo/`) para `https://<seu-dominio-railway>`.

### 9.3 Limitação conhecida: mídia enviada por usuário

`MEDIA_ROOT` (avatares, logos de time, fotos de jogador, imagens de
artigo...) continua sendo o disco local do container por padrão — em
Railway (como na maioria dos PaaS), esse disco **não é persistente entre
deploys**: um novo deploy substitui o container inteiro, e qualquer arquivo
enviado por um usuário desde o último deploy some. Para produção de
verdade, o caminho é trocar o `default` em `STORAGES` (`config/settings.py`)
por um backend de armazenamento em nuvem (`django-storages` + S3/R2/GCS) ou
anexar um **Volume** persistente do Railway em `/app/media` — nenhum dos
dois foi configurado aqui ainda, fica como próximo passo quando o site
começar a receber uploads de verdade.
