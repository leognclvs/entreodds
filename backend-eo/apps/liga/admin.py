from django.contrib import admin
from unfold.admin import ModelAdmin, StackedInline
from apps.core.product_features import DormantGamesAdminMixin

from .models import (
    LigaConfigGlobal,
    LigaDivisao,
    LigaDivisaoConfig,
    LigaGrupo,
    LigaGrupoMembro,
    LigaHistoricoMovimentacao,
    LigaMembroAtual,
    LigaRecompensa,
    LigaRecord,
    LigaTemporada,
    LigaTitulo,
)


class LigaDivisaoConfigInline(StackedInline):
    model = LigaDivisaoConfig
    extra = 0


@admin.register(LigaDivisao)
class LigaDivisaoAdmin(ModelAdmin):
    list_display = ["nome", "nivel", "ordem"]
    list_filter = ["nivel"]
    inlines = [LigaDivisaoConfigInline]


@admin.register(LigaConfigGlobal)
class LigaConfigGlobalAdmin(ModelAdmin):
    list_display = ["duracao_temporada_dias", "recompensas_ativas"]


@admin.register(LigaTemporada)
class LigaTemporadaAdmin(ModelAdmin):
    list_display = ["numero", "status", "data_inicio", "data_fim"]
    list_filter = ["status"]


@admin.register(LigaGrupo)
class LigaGrupoAdmin(ModelAdmin):
    list_display = ["divisao", "grupo_numero", "temporada", "status"]
    list_filter = ["status", "divisao"]


@admin.register(LigaGrupoMembro)
class LigaGrupoMembroAdmin(ModelAdmin):
    list_display = ["user", "grupo", "pontos", "posicao", "resultado"]
    list_filter = ["resultado"]


@admin.register(LigaMembroAtual)
class LigaMembroAtualAdmin(ModelAdmin):
    list_display = ["user", "divisao", "grupo", "ultimo_pontos"]
    list_filter = ["divisao"]


@admin.register(LigaHistoricoMovimentacao)
class LigaHistoricoMovimentacaoAdmin(ModelAdmin):
    list_display = ["user", "tipo", "temporada", "divisao_origem", "divisao_destino"]
    list_filter = ["tipo"]


@admin.register(LigaTitulo)
class LigaTituloAdmin(ModelAdmin):
    list_display = ["user", "tipo", "temporada", "grupo"]
    list_filter = ["tipo"]


@admin.register(LigaRecord)
class LigaRecordAdmin(ModelAdmin):
    list_display = ["user", "tipo", "valor", "atingido_em"]


@admin.register(LigaRecompensa)
class LigaRecompensaAdmin(DormantGamesAdminMixin, ModelAdmin):
    list_display = ["divisao", "posicao_min", "posicao_max", "tackle_amount", "ativo"]
    list_filter = ["divisao", "ativo"]
