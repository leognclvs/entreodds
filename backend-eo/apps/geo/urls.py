"""
Rotas do app `geo`.

`DefaultRouter` é uma classe do DRF que, dado um ViewSet, gera sozinha todas
as rotas padrão de um CRUD REST (list/create/retrieve/update/destroy) com os
nomes de URL convencionais. Registramos um router por recurso e depois
incluímos `router.urls` no `urlpatterns` — assim não precisamos escrever
`path("paises/", ...)`, `path("paises/<uuid:pk>/", ...)` etc. na mão para
cada um dos sete models deste app.
"""

from rest_framework.routers import DefaultRouter

from .views import (
    GeoBairroViewSet,
    GeoCidadeViewSet,
    GeoEstadoViewSet,
    GeoMunicipioBairroViewSet,
    GeoMunicipioViewSet,
    GeoPaisViewSet,
    GeoRegionalViewSet,
)

router = DefaultRouter()
router.register("paises", GeoPaisViewSet, basename="geo-pais")
router.register("estados", GeoEstadoViewSet, basename="geo-estado")
router.register("regionais", GeoRegionalViewSet, basename="geo-regional")
router.register("cidades", GeoCidadeViewSet, basename="geo-cidade")
router.register("bairros", GeoBairroViewSet, basename="geo-bairro")
router.register("municipios", GeoMunicipioViewSet, basename="geo-municipio")
router.register("municipio-bairro", GeoMunicipioBairroViewSet, basename="geo-municipio-bairro")

urlpatterns = router.urls
