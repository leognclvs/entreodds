"""
Registro dos models deste app no Django admin (painel web em /admin/).

Registrar um model aqui é o que faz ele aparecer na tela de administração —
sem isso, o model existe no banco mas não tem nenhuma interface pronta para
gerenciá-lo manualmente. `list_display` controla quais colunas aparecem na
listagem; `list_filter` adiciona filtros na barra lateral; `search_fields`
habilita a caixa de busca no topo.
"""

from django.contrib import admin, messages
from unfold.admin import ModelAdmin

from apps.liga.services import apagar_bots_do_bairro, criar_bots

from .models import (
    GeoBairro,
    GeoCidade,
    GeoEstado,
    GeoMunicipio,
    GeoMunicipioBairro,
    GeoPais,
    GeoRegional,
)


@admin.register(GeoPais)
class GeoPaisAdmin(ModelAdmin):
    list_display = ["nome", "codigo", "status", "ordem"]
    list_filter = ["status"]
    search_fields = ["nome", "codigo"]


@admin.register(GeoEstado)
class GeoEstadoAdmin(ModelAdmin):
    list_display = ["nome", "codigo", "pais", "status", "ordem"]
    list_filter = ["status", "pais"]
    search_fields = ["nome", "codigo"]


@admin.register(GeoRegional)
class GeoRegionalAdmin(ModelAdmin):
    list_display = ["nome", "codigo", "estado", "status", "ordem"]
    list_filter = ["status", "estado"]
    search_fields = ["nome", "codigo"]


@admin.register(GeoCidade)
class GeoCidadeAdmin(ModelAdmin):
    list_display = ["nome", "codigo", "regional", "status", "ordem"]
    list_filter = ["status", "regional"]
    search_fields = ["nome", "codigo"]


@admin.register(GeoBairro)
class GeoBairroAdmin(ModelAdmin):
    list_display = ["nome", "codigo", "cidade", "status", "ordem"]
    list_filter = ["status", "cidade"]
    search_fields = ["nome", "codigo"]
    actions = ["criar_10_bots", "apagar_bots_do_bairro_selecionado"]

    @admin.action(description="Liga: criar 10 bots neste(s) domicílio(s)")
    def criar_10_bots(self, request, queryset):
        # Réplica de `liga_criar_bots()` do original — preenche grupos de
        # bairros com poucos usuários reais (ver
        # `LigaDivisaoConfig.min_participantes_para_abrir_grupo`). Rodável
        # várias vezes seguidas caso o staff queira mais de 10 por vez.
        total = sum(criar_bots(bairro=bairro, quantidade=10) for bairro in queryset)
        self.message_user(request, f"{total} bot(s) criado(s).", level=messages.SUCCESS)

    @admin.action(description="Liga: apagar todos os bots deste(s) domicílio(s)")
    def apagar_bots_do_bairro_selecionado(self, request, queryset):
        total = sum(apagar_bots_do_bairro(bairro) for bairro in queryset)
        self.message_user(request, f"{total} bot(s) apagado(s).", level=messages.SUCCESS)


@admin.register(GeoMunicipio)
class GeoMunicipioAdmin(ModelAdmin):
    list_display = ["nome", "uf", "ibge_codigo"]
    search_fields = ["nome", "ibge_codigo"]


@admin.register(GeoMunicipioBairro)
class GeoMunicipioBairroAdmin(ModelAdmin):
    list_display = ["municipio", "bairro"]
    search_fields = ["municipio__nome", "bairro__nome"]
