"""
Roteador de URLs raiz do projeto.

O Django resolve cada requisição percorrendo `urlpatterns` de cima para
baixo até achar o primeiro padrão que casa com o caminho pedido. Aqui só
ficam as rotas "de nível de projeto" (admin, autenticação, documentação); as
rotas de cada domínio (partidas, odds, bolões...) vivem no `urls.py` de cada
app dentro de `apps/` e são "importadas" para dentro deste arquivo via
`include()` — assim cada app continua dono das suas próprias rotas, e este
arquivo funciona como um índice geral.
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
    TokenVerifyView,
)

urlpatterns = [
    # Painel administrativo nativo do Django — interface web para
    # staff/superusuários cadastrarem e editarem dados diretamente no banco,
    # sem precisar de uma tela própria no frontend. Útil também para
    # inspecionar dados durante o desenvolvimento.
    path("admin/", admin.site.urls),

    # ─── Autenticação (JWT via SimpleJWT) ──────────────────────────────────
    # POST {"username": ..., "password": ...} → {"access": ..., "refresh": ...}
    path("api/auth/token/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    # POST {"refresh": ...} → {"access": ...} (novo access token, sem repetir a senha)
    path("api/auth/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    # POST {"token": ...} → 200 OK se o token ainda é válido, 401 caso contrário
    path("api/auth/token/verify/", TokenVerifyView.as_view(), name="token_verify"),

    # ─── Documentação da API (gerada automaticamente pelo drf-spectacular) ─
    # /api/schema/ → o arquivo bruto OpenAPI (YAML), consumido por ferramentas
    # /api/docs/   → interface Swagger UI (navegável, permite testar chamadas)
    # /api/redoc/  → interface ReDoc (documentação em formato de leitura)
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),

    # ─── Rotas de cada app de domínio ───────────────────────────────────────
    # Adicionadas incrementalmente à medida que cada app é criado.
    path("api/geo/", include("apps.geo.urls")),
    path("api/accounts/", include("apps.accounts.urls")),
    path("api/content/", include("apps.content.urls")),
    path("api/catalog/", include("apps.catalog.urls")),
    path("api/odds/", include("apps.odds.urls")),
    path("api/calculators/", include("apps.calculators.urls")),
    path("api/predictions/", include("apps.predictions.urls")),
    path("api/social/", include("apps.social.urls")),
    path("api/boloes/", include("apps.boloes.urls")),
    path("api/billing/", include("apps.billing.urls")),
    path("api/liga/", include("apps.liga.urls")),
    path("api/analytics/", include("apps.analytics.urls")),
    path("api/sofascore/", include("apps.sofascore.urls")),
    path("api/studio/", include("apps.studio.urls")),
]

# Serve os arquivos de MEDIA_ROOT (logos de time/competição, fotos de jogador...) em
# desenvolvimento — em produção isso é responsabilidade do servidor web (nginx/etc.), nunca do
# Django, por isso só é adicionado quando DEBUG=True.
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
else:
    from django.urls import re_path
    from apps.catalog.media import catalog_image
    urlpatterns += [re_path(r"^media/(?P<path>.+)$", catalog_image, name="catalog-media")]
