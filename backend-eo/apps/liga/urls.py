from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    LigaConfigGlobalView,
    LigaDivisaoConfigViewSet,
    LigaDivisaoViewSet,
    LigaGrupoMembroViewSet,
    LigaGrupoViewSet,
    LigaHistoricoMovimentacaoViewSet,
    LigaMembroAtualViewSet,
    LigaRecompensaViewSet,
    LigaRecordViewSet,
    LigaTemporadaViewSet,
    LigaTituloViewSet,
)

router = DefaultRouter()
router.register("divisoes", LigaDivisaoViewSet, basename="liga-divisao")
router.register("divisao-configs", LigaDivisaoConfigViewSet, basename="liga-divisao-config")
router.register("temporadas", LigaTemporadaViewSet, basename="liga-temporada")
router.register("grupos", LigaGrupoViewSet, basename="liga-grupo")
router.register("grupo-membros", LigaGrupoMembroViewSet, basename="liga-grupo-membro")
router.register("posicao-atual", LigaMembroAtualViewSet, basename="liga-membro-atual")
router.register("historico", LigaHistoricoMovimentacaoViewSet, basename="liga-historico")
router.register("titulos", LigaTituloViewSet, basename="liga-titulo")
router.register("recordes", LigaRecordViewSet, basename="liga-record")
router.register("recompensas", LigaRecompensaViewSet, basename="liga-recompensa")

urlpatterns = [
    path("config/", LigaConfigGlobalView.as_view(), name="liga-config"),
    *router.urls,
]
