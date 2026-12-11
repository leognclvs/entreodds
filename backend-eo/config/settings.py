"""
Arquivo central de configuração do projeto Django "EntreOdds".

Todo projeto Django tem um "projeto" (este `config/`, que contém as
configurações globais) e vários "apps" (módulos de funcionalidade, em
`apps/`). Este arquivo é lido uma única vez quando o servidor sobe e define
literalmente tudo: quais apps estão ativos, como conectar no banco de dados,
como autenticar usuários, quais idiomas/fuso-horário usar, etc.

Boas práticas seguidas aqui, e o porquê:

1. **Segredos fora do código-fonte.** `SECRET_KEY`, credenciais do Stripe e
   qualquer outro dado sensível NUNCA ficam escritos direto neste arquivo.
   Eles vêm de variáveis de ambiente, lidas de um arquivo `.env` (que fica
   fora do controle de versão — veja `.gitignore`) através da biblioteca
   `django-environ`. Isso permite que cada ambiente (sua máquina, produção,
   CI) tenha valores diferentes sem precisar tocar no código.

2. **Neon como banco único.** Site, admin e workers compartilham o PostgreSQL
   configurado em NEON_DATABASE_URL. SQLite em memória fica restrito aos testes.
"""

from datetime import timedelta
from pathlib import Path

import environ
from config.database import neon_database

from config.admin_nav import SIDEBAR_NAVIGATION

# ─── Caminhos base ──────────────────────────────────────────────────────────
# BASE_DIR aponta para a pasta raiz do projeto (onde está o manage.py).
# `Path(__file__)` é o caminho deste próprio arquivo (config/settings.py);
# `.resolve()` transforma em caminho absoluto; `.parent.parent` sobe duas
# pastas: de config/settings.py para config/, e de config/ para a raiz.
BASE_DIR = Path(__file__).resolve().parent.parent

# ─── Variáveis de ambiente (.env) ───────────────────────────────────────────
# `environ.Env` cria um leitor de variáveis de ambiente com valores padrão e
# conversão de tipo automática (ex.: a string "True" do .env vira o bool
# Python `True`). Os `casts` abaixo dizem ao django-environ que tipo cada
# variável deve virar, e o segundo argumento de cada tupla é o valor padrão
# usado quando a variável não existe no .env (importante para dev local).
env = environ.Env(
    DEBUG=(bool, True),
    ALLOWED_HOSTS=(list, ["localhost", "127.0.0.1"]),
    CORS_ALLOWED_ORIGINS=(list, ["http://localhost:5173", "http://127.0.0.1:5173"]),
)

# Lê o arquivo `.env` na raiz do projeto, se ele existir. Em produção, as
# variáveis normalmente já vêm do próprio ambiente (painel de hospedagem),
# então a ausência do arquivo não é um erro.
_env_file = BASE_DIR / ".env"
if _env_file.exists():
    environ.Env.read_env(str(_env_file))

# ─── Segurança básica ───────────────────────────────────────────────────────
# SECRET_KEY é usada pelo Django para assinar cookies de sessão, tokens de
# reset de senha, etc. Se vazar, um atacante pode forjar essas assinaturas.
# O valor padrão abaixo só existe para o projeto "funcionar out-of-the-box"
# em desenvolvimento; em produção, SEMPRE defina EO_SECRET_KEY no ambiente.
SECRET_KEY = env("EO_SECRET_KEY", default="django-insecure-dev-key-troque-em-producao")

# DEBUG=True faz o Django mostrar páginas de erro detalhadas (com stack
# trace e valores de variáveis) — extremamente útil em desenvolvimento e
# extremamente perigoso em produção (vaza informação interna do sistema).
DEBUG = env.bool("DEBUG", default=True)

# Lista de domínios/IPs que têm permissão de servir este projeto Django.
# É uma proteção contra ataques de "HTTP Host header": sem essa checagem,
# um atacante poderia manipular o cabeçalho Host da requisição para envenenar
# links de reset de senha, por exemplo.
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])

# Railway (e a maioria dos PaaS) termina HTTPS na borda/proxy deles e repassa
# a requisição pro container por HTTP puro — sem este header, o Django
# achava que TODA requisição era insegura (mesmo as que chegaram por HTTPS
# de verdade) e entrava em loop de redirecionamento com `SECURE_SSL_REDIRECT`.
# Os dois só têm efeito com DEBUG=False, pra não atrapalhar o dev local.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = not DEBUG
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG


# ─── Apps instalados ────────────────────────────────────────────────────────
# Cada string aqui é um app Django. A ordem geralmente não importa, exceto
# quando um app depende de outro estar carregado antes (ex.: templates).
INSTALLED_APPS = [
    # "unfold" PRECISA vir antes de "django.contrib.admin": os dois têm um
    # template `admin/base.html` com o mesmo nome, e o Django usa o primeiro
    # app da lista que tiver o arquivo — colocar "unfold" antes garante que
    # o visual novo (não o padrão do Django) seja o escolhido. O app também
    # troca `django.contrib.admin.site` por um `UnfoldAdminSite` customizado
    # assim que carrega (ver `unfold/apps.py`), então nenhuma outra mudança
    # de configuração é necessária para os `@admin.register(...)` que já
    # existem em cada app funcionarem com o novo visual.
    "unfold",
    "unfold.contrib.filters",  # filtros de lista com visual do Unfold (dropdown, intervalo de datas...)
    # Apps nativos do Django (admin, autenticação, sessões, etc.)
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Bibliotecas de terceiros
    "rest_framework",  # Django REST Framework: transforma models em API JSON
    "rest_framework_simplejwt",  # autenticação via JSON Web Token
    "rest_framework_simplejwt.token_blacklist",  # permite invalidar refresh tokens (logout real)
    "corsheaders",  # libera o frontend (outra origem/porta) a chamar esta API
    "django_filters",  # habilita `filterset_fields` nos ViewSets (ver DEFAULT_FILTER_BACKENDS abaixo)
    "drf_spectacular",  # gera a documentação OpenAPI/Swagger automaticamente
    # Apps locais do EntreOdds (cada um documentado em seu próprio README/docstrings).
    # São adicionados aqui à medida que são criados, na ordem de dependência
    # de chaves estrangeiras (um app que referencia outro precisa que o
    # referenciado já esteja registrado).
    "apps.geo",
    "apps.accounts",
    "apps.content",
    "apps.catalog",
    "apps.odds",
    "apps.calculators",
    "apps.predictions",
    "apps.social",
    "apps.boloes",
    "apps.billing",
    "apps.liga",
    "apps.analytics",
    "apps.sofascore",
    "apps.studio",
]

# Diz ao Django "não use o model de usuário padrão (django.contrib.auth.User),
# use o nosso, customizado". Isso PRECISA ser definido antes da primeira
# migração ser aplicada — trocar depois exige recriar o banco do zero, porque
# várias tabelas guardam chave estrangeira para a tabela de usuários.
AUTH_USER_MODEL = "accounts.User"

MIDDLEWARE = [
    # CorsMiddleware precisa vir o mais cedo possível na lista, antes de
    # qualquer middleware que possa gerar uma resposta (para garantir que os
    # cabeçalhos CORS sejam adicionados mesmo em respostas de erro/redirect).
    "corsheaders.middleware.CorsMiddleware",
    "apps.core.middleware.ProductFeaturesMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.gzip.GZipMiddleware",
    # Serve os arquivos de STATIC_ROOT diretamente do processo Django, com
    # cache/compressão — sem isso, um host sem servidor de arquivos estático
    # separado (Railway, Render...) deixaria o CSS/JS do Django Admin/Unfold
    # quebrado em produção (só funciona com DEBUG=True, que serve estático
    # via `django.contrib.staticfiles` de um jeito não recomendado pra prod).
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # Por último: só vê (e guarda) a resposta final da view, e responde cache hits sem tocar no banco.
    "apps.core.middleware.PublicReadCacheMiddleware",
]

# Cache em memória (por processo) das leituras públicas — ver apps/core/middleware.py.
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "OPTIONS": {"MAX_ENTRIES": 2000}}}
PUBLIC_CACHE_SECONDS = env.int("PUBLIC_CACHE_SECONDS", default=30)
# Memória curta do escopo de coleta (ligas selecionadas no admin) — ver apps/sofascore/scope.py.
# Nome de exibição por torneio (ID do Sofascore). A coleta e as telas usam este nome no lugar do da fonte.
# Pedidos por segundo ao Sofascore (1 = padrão seguro). Ao primeiro bloqueio o processo volta sozinho para 1.
SOFASCORE_REQUESTS_PER_SECOND = env.float("SOFASCORE_REQUESTS_PER_SECOND", default=1.0)
# Controle opcional por processo, usado na coleta finita para testar 1/2 pedidos/s.
SOFASCORE_RATE_CONTROL_FILE = env("SOFASCORE_RATE_CONTROL_FILE", default="")
COMPETITION_NAME_OVERRIDES = {
    325: "Brasileirão Série A", 390: "Brasileirão Série B", 1281: "Brasileirão Série C", 10326: "Brasileirão Série D",
    19: "FA Cup", 21: "EFL Cup", 217: "DFB Pokal", 336: "Taça de Portugal",
    7: "Champions League", 679: "Europa League", 17015: "Conference League", 384: "Libertadores", 480: "Sudamericana",
    238: "Primeira Liga", 239: "Segunda Liga",
    18: "EFL Championship", 24: "EFL League One", 25: "EFL League Two",
    372: "Paulistão Série A1", 1234: "Paulistão Série A2", 382: "Campeonato Paranaense", 20096: "Paranaense 2ª Divisão",
    23: "Serie A", 53: "Serie B", 328: "Coppa Italia", 34: "Ligue 1", 182: "Ligue 2", 335: "Coupe de France",
    8: "LaLiga", 54: "LaLiga 2", 329: "Copa del Rey",
}
# Quanto tempo a previsão de uma partida fica em memória (muda só quando outra partida termina).
PREDICTION_CACHE_SECONDS = env.int("PREDICTION_CACHE_SECONDS", default=600)
SCOPE_CACHE_SECONDS = env.int("SCOPE_CACHE_SECONDS", default=5)

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        # Necessário mesmo numa API "pura": o Django admin e a browsable API
        # do DRF usam templates HTML por baixo dos panos.
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"


# ─── Banco de dados ─────────────────────────────────────────────────────────
# https://docs.djangoproject.com/en/6.1/ref/settings/#databases
#
# Web, admin e workers compartilham o Neon. NEON_DATABASE_URL tem prioridade
# sobre o Postgres injetado pelo Railway; DATABASE_URL só é aceita se também
# apontar ao Neon. Uma configuração incorreta interrompe a inicialização com
# uma mensagem sem credenciais, em vez de abrir outro banco silenciosamente.
# Somente config.test_settings usa SQLite em memória para testes isolados.
DATABASES = {"default": neon_database(
    env("NEON_DATABASE_URL", default=""),
    env("DATABASE_URL", default=""),
    testing=env("DJANGO_SETTINGS_MODULE", default="") == "config.test_settings",
)}

# Tipo de chave primária automática para models que NÃO definem uma PK
# explícita. Os models de domínio deste projeto definem UUID manualmente
# (replicando a convenção do banco original em Supabase), mas alguns models
# auxiliares de bibliotecas de terceiros usam esse padrão.
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# ─── Validação de senha ─────────────────────────────────────────────────────
# Regras aplicadas ao criar/trocar senha de usuário (não têm efeito sobre
# senhas já existentes). Cada validador é independente e todos rodam.
AUTH_PASSWORD_VALIDATORS = [
    {
        # Impede senha igual (ou muito parecida) com nome/email/username do usuário.
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        # Exige tamanho mínimo (padrão: 8 caracteres).
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        # Bloqueia as ~20 mil senhas mais comuns (lista embutida no Django).
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        # Impede senha composta só de números (ex.: "12345678").
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]


# ─── Internacionalização ────────────────────────────────────────────────────
# Projeto em português do Brasil, fuso de São Paulo (ajustável via .env caso
# o deploy final rode em outro fuso).
LANGUAGE_CODE = env("LANGUAGE_CODE", default="pt-br")
TIME_ZONE = env("TIME_ZONE", default="America/Sao_Paulo")
USE_I18N = True
# USE_TZ=True faz o Django guardar todo datetime em UTC no banco e converter
# para o fuso local só na exibição — evita bugs de horário de verão/fuso ao
# comparar datas entre diferentes partes do sistema.
USE_TZ = True


# ─── Arquivos estáticos e de mídia ──────────────────────────────────────────
# STATIC = CSS/JS do admin do Django. MEDIA = arquivos enviados por usuários
# (avatar de perfil, escudo de time, logo de casa de aposta, foto de
# jogador...), servidos via Pillow/ImageField nos models.
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

# `CompressedManifestStaticFilesStorage` (via WhiteNoise) versiona cada
# arquivo estático pelo hash do conteúdo (ex.: `admin.a1b2c3.css`) e serve
# com cache-control agressivo — o navegador nunca baixa de novo um arquivo
# que não mudou, e nunca serve uma versão velha em cache depois de um deploy.
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}


# ─── Django REST Framework ──────────────────────────────────────────────────
REST_FRAMEWORK = {
    # Como a API descobre "quem está fazendo esta requisição":
    # 1) JWTAuthentication: lê o cabeçalho `Authorization: Bearer <token>`
    #    (usado pelo frontend React/Next.js em produção).
    # 2) SessionAuthentication: reaproveita o login do Django admin, o que
    #    permite testar a API pela "browsable API" (interface HTML que o DRF
    #    gera sozinho) já logado, sem precisar gerar um token na mão.
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    # Padrão global: qualquer um pode LER (GET), só usuário autenticado pode
    # ESCREVER (POST/PUT/PATCH/DELETE). Cada view pode sobrescrever isso com
    # uma regra mais específica (ex.: só staff escreve, ou só o dono edita).
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticatedOrReadOnly",
    ],
    # Pagina automaticamente qualquer lista retornada pela API, para nunca
    # devolver "todas as 50 mil partidas" numa única resposta gigante.
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 25,
    # Gera o schema OpenAPI (usado pelo drf-spectacular) a partir da
    # introspecção automática dos ViewSets/Serializers.
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    # Converte django.core.exceptions.ValidationError (levantada por vários
    # services.py como erro de regra de negócio) em 400 com mensagem clara,
    # em vez do 500 que o DRF devolveria por não reconhecer essa exceção
    # nativamente — ver apps/core/exceptions.py para o motivo completo.
    "EXCEPTION_HANDLER": "apps.core.exceptions.exception_handler",
    # Filtros disponíveis por padrão em toda ViewSet:
    # - DjangoFilterBackend: ativa o atributo `filterset_fields` (filtro exato
    #   por campo, ex.: `?team=<uuid>`, `?sofascore_id=123`) — sem ele,
    #   `filterset_fields` fica silenciosamente sem efeito nenhum.
    # - SearchFilter/OrderingFilter: ativam `search_fields`/`ordering_fields`.
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
}

# ─── SimpleJWT (autenticação por token) ─────────────────────────────────────
# Fluxo: o cliente faz POST em /api/auth/token/ com email+senha e recebe um
# par (access, refresh). O `access` vai no header Authorization de cada
# requisição e expira rápido (curta duração = menor janela de risco se
# vazar). Quando expira, o cliente troca o `refresh` por um novo `access` em
# /api/auth/token/refresh/, sem precisar pedir a senha de novo. O `refresh`
# dura mais, mas é rotacionado (um novo é emitido a cada uso) e o antigo é
# colocado na blacklist — assim um refresh token roubado e reaproveitado
# depois do uso legítimo já não funciona mais.
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=30),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

# ─── drf-spectacular (documentação OpenAPI/Swagger) ─────────────────────────
# Gera automaticamente, a partir do código (models/serializers/views), uma
# especificação OpenAPI navegável em /api/docs/. Isso complementa o README:
# o README explica o "porquê" das coisas, o Swagger mostra o "o quê" sempre
# atualizado (campo por campo, endpoint por endpoint) porque é gerado do
# próprio código a cada requisição, nunca fica desatualizado.
SPECTACULAR_SETTINGS = {
    "TITLE": "EntreOdds API",
    "DESCRIPTION": (
        "API completa da plataforma EntreOdds: catálogo esportivo, odds e "
        "mercados, calculadoras de valor esperado/Kelly, motor de previsão, "
        "diário de apostas, bolões, Liga geográfica, gamificação, loja e "
        "assinatura Premium."
    ),
    "VERSION": "1.0.0",
    # Não serve o schema.yml bruto na mesma rota da UI — só a interface.
    "SERVE_INCLUDE_SCHEMA": False,
}

# ─── CORS (Cross-Origin Resource Sharing) ───────────────────────────────────
# O frontend (React/Vite, rodando em outra porta, ex. localhost:5173) e este
# backend (localhost:8000) são "origens" diferentes do ponto de vista do
# navegador. Sem CORS liberado, o navegador bloqueia a requisição do
# frontend por segurança (mesmo que o backend responderia normalmente).
# Em desenvolvimento (DEBUG=True) liberamos qualquer origem para não travar
# o dia a dia; em produção, a lista vem explicitamente do .env
# (CORS_ALLOWED_ORIGINS), restrita ao(s) domínio(s) real(is) do frontend.
CORS_ALLOW_ALL_ORIGINS = DEBUG
CORS_ALLOWED_ORIGINS = env.list(
    "CORS_ALLOWED_ORIGINS",
    default=["http://localhost:5173", "http://127.0.0.1:5173"],
)
# Permite que o frontend envie o cabeçalho Authorization e receba/envie
# cookies de sessão (necessário para a SessionAuthentication acima).
CORS_ALLOW_CREDENTIALS = True

# URL pública deste backend — usada só por `apps.sofascore.client` pra
# montar as URLs de imagem (escudo/foto/logo) que o navegador do visitante
# carrega via `ImageProxyView` (o Sofascore bloqueia download direto pelo
# navegador, só o backend consegue driblar isso — ver client.py). Em
# produção, DEFINA no .env do Railway o mesmo domínio que
# `VITE_API_BASE_URL` usa no frontend (ex.: "https://algo.up.railway.app");
# sem isso as imagens funcionam em dev mas quebram em produção.
_railway_public_domain = env("RAILWAY_PUBLIC_DOMAIN", default="")
PUBLIC_BASE_URL = env("PUBLIC_BASE_URL", default=f"https://{_railway_public_domain}" if _railway_public_domain else "http://127.0.0.1:8000")

# True = o site lê SOMENTE do banco (dados gravados por `manage.py sync_sofascore`) e nunca chama o Sofascore.
SOFASCORE_OFFLINE = env.bool("SOFASCORE_OFFLINE", default=True)
CATALOG_ALLOWED_SEASONS = ((17, 96668),)  # Seed; staff selections in TrackedLeague extend the scope.
SOFASCORE_JSON_ENABLED = env.bool("SOFASCORE_JSON_ENABLED", default=True)
LEGACY_GAME_FEATURES_ENABLED = env.bool("LEGACY_GAME_FEATURES_ENABLED", default=False)
HONOR_LEAGUE_ENABLED = env.bool("HONOR_LEAGUE_ENABLED", default=True)


# ─── Unfold (tema visual do Django Admin) ───────────────────────────────────
# O Django Admin, do jeito que vem "de fábrica", é funcional mas visualmente
# datado (a mesma cara desde 2005). O Unfold substitui só o VISUAL — todo o
# resto (registro de models via `@admin.register`, permissões, formulários)
# continua exatamente como já era, o Unfold só troca os templates/CSS por
# uma interface moderna (baseada em Tailwind CSS), com tema claro/escuro
# nativo (alternador já vem pronto, sem configuração extra) e uma paleta de
# cores customizável.
UNFOLD = {
    "SITE_TITLE": "EntreOdds Admin",
    "SITE_HEADER": "EntreOdds",
    "SITE_SUBHEADER": "Painel administrativo",
    # Ícone (Material Symbols) mostrado ao lado do nome do site no topo do menu.
    "SITE_SYMBOL": "sports_soccer",
    "SHOW_HISTORY": True,
    "SHOW_VIEW_ON_SITE": True,
    # Paleta de cor de destaque ("primary") em verde-esmeralda — a mesma cor
    # usada como padrão em `apps.catalog.CompetitionRule.color` (zonas de
    # classificação da tabela no site original), para manter uma identidade
    # visual consistente entre o admin e o produto.
    "COLORS": {
        "primary": {
            "50": "oklch(97.9% .021 166.113)",
            "100": "oklch(95% .052 163.051)",
            "200": "oklch(90.5% .093 164.15)",
            "300": "oklch(84.5% .143 164.978)",
            "400": "oklch(76.5% .177 163.223)",
            "500": "oklch(69.6% .17 162.48)",
            "600": "oklch(59.6% .145 163.225)",
            "700": "oklch(50.8% .118 165.612)",
            "800": "oklch(43.2% .095 166.913)",
            "900": "oklch(37.8% .077 168.94)",
            "950": "oklch(26.2% .051 172.552)",
        },
    },
    # Busca por Cmd/Ctrl+K: encontra registros de qualquer model registrado
    # no admin, não só os da tela atual — grande ganho de navegação num
    # projeto com ~75 tabelas espalhadas em 13 seções.
    "COMMAND": {
        "search_models": True,
        "show_history": True,
    },
    "SIDEBAR": {
        "show_search": True,
        # `show_all_applications=False`: usa a navegação CUSTOMIZADA abaixo
        # (agrupada por domínio: Catálogo, Odds, Liga...) em vez da lista
        # automática do Django (agrupada por nome técnico do app Python).
        "show_all_applications": False,
        "navigation": SIDEBAR_NAVIGATION,
    },
}


# ─── Stripe (billing) ────────────────────────────────────────────────────────
# Chaves lidas do ambiente — nunca hardcoded. Ficam vazias por padrão; os
# endpoints de checkout/webhook do app `billing` falham de forma explícita
# (erro claro) se forem chamados sem essas chaves configuradas, em vez de
# falhar silenciosamente.
STRIPE_SECRET_KEY = env("STRIPE_SECRET_KEY", default="")
STRIPE_PUBLISHABLE_KEY = env("STRIPE_PUBLISHABLE_KEY", default="")
# Dois webhooks separados (loja vs. assinatura), replicando a decisão do
# projeto original de não misturar os dois fluxos de pagamento.
STRIPE_STORE_WEBHOOK_SECRET = env("STRIPE_STORE_WEBHOOK_SECRET", default="")
STRIPE_SUBSCRIPTION_WEBHOOK_SECRET = env("STRIPE_SUBSCRIPTION_WEBHOOK_SECRET", default="")
