"""
Navegação lateral customizada do admin (Django Unfold).

Por que este arquivo existe separado de `settings.py`: a lista de navegação
é grande (agrupa os ~75 models do projeto em 13 seções temáticas, cada uma
com um ícone) — deixá-la solta dentro de `settings.py` tornaria aquele
arquivo difícil de ler. Aqui, cada função `_grupo_xxx()` monta UM grupo do
menu lateral; `SIDEBAR_NAVIGATION` é a lista final, na ordem em que os
grupos aparecem no menu.

Os nomes de ícone usados em `"icon"` vêm do conjunto **Material Symbols**
(Google) — é o conjunto de ícones que o próprio Unfold usa e já carrega;
qualquer nome válido em https://fonts.google.com/icons funciona aqui sem
precisar instalar nada a mais.

Cada item usa `reverse_lazy(...)` (não `reverse(...)`) porque este arquivo é
importado por `settings.py`, ANTES do Django terminar de carregar as URLs de
todos os apps — `reverse_lazy` adia a resolução da URL até o momento em que
a página é realmente renderizada, quando tudo já está pronto.
"""

from django.urls import reverse_lazy
from django.utils.translation import gettext_lazy as _


def _item(title, icon, app_label, model_name):
    """Monta um item de menu apontando para a listagem (`changelist`) de um model."""
    return {
        "title": title,
        "icon": icon,
        "link": reverse_lazy(f"admin:{app_label}_{model_name}_changelist"),
    }


SIDEBAR_NAVIGATION = [
    {
        "title": _("Contas"),
        "icon": "person",
        "collapsible": True,
        "items": [
            _item(_("Usuários"), "account_circle", "accounts", "user"),
            _item(_("Perfis"), "badge", "accounts", "profile"),
            _item(_("Links de Convite"), "mail", "accounts", "invitelink"),
            _item(_("Config. do Site"), "settings", "accounts", "siteconfig"),
            _item(_("Flags do Site"), "flag", "accounts", "siteflag"),
        ],
    },
    {
        "title": _("Geografia (Liga)"),
        "icon": "map",
        "collapsible": True,
        "items": [
            _item(_("Países"), "public", "geo", "geopais"),
            _item(_("Estados"), "location_on", "geo", "geoestado"),
            _item(_("Regionais"), "location_on", "geo", "georegional"),
            _item(_("Cidades"), "location_city", "geo", "geocidade"),
            _item(_("Bairros"), "holiday_village", "geo", "geobairro"),
            _item(_("Municípios"), "signpost", "geo", "geomunicipio"),
        ],
    },
    {
        "title": _("Conteúdo Editorial"),
        "icon": "article",
        "collapsible": True,
        "items": [
            _item(_("Artigos"), "newspaper", "content", "article"),
            _item(_("Autores"), "edit_note", "content", "author"),
            _item(_("Artigos Salvos"), "bookmark", "content", "savedpost"),
        ],
    },
    {
        "title": _("Catálogo Esportivo"),
        "icon": "sports_soccer",
        "collapsible": True,
        "items": [
            _item(_("Partidas"), "stadium", "catalog", "match"),
            _item(_("Eventos de Partida"), "sports", "catalog", "matchevent"),
            _item(_("Estatísticas de Jogador"), "query_stats", "catalog", "playermatchstat"),
            _item(_("Times"), "shield", "catalog", "team"),
            _item(_("Jogadores"), "sports_soccer", "catalog", "player"),
            _item(_("Transferências"), "sync_alt", "catalog", "playertransfer"),
            _item(_("Competições"), "emoji_events", "catalog", "competition"),
            _item(_("Temporadas"), "event_repeat", "catalog", "season"),
            _item(_("Regras de Classificação"), "rule", "catalog", "competitionrule"),
            _item(_("Campeões"), "military_tech", "catalog", "competitionchampion"),
            _item(_("Ajustes de Tabela"), "tune", "catalog", "standingsadjustment"),
            _item(_("Países (catálogo)"), "public", "catalog", "country"),
        ],
    },
    {
        "title": _("Odds e Mercados"),
        "icon": "monitoring",
        "collapsible": True,
        "items": [
            _item(_("Oportunidades de Aposta"), "trending_up", "odds", "bettingopportunity"),
            _item(_("Odds Históricas"), "history", "odds", "matchmarketodds"),
            _item(_("Mercados"), "list_alt", "odds", "market"),
            _item(_("Casas de Aposta"), "storefront", "odds", "bookmaker"),
        ],
    },
    {
        "title": _("Calculadoras"),
        "icon": "calculate",
        "collapsible": True,
        "items": [
            _item(_("Palpites Públicos"), "how_to_vote", "calculators", "publicprediction"),
            _item(_("Diário de Apostas"), "menu_book", "calculators", "betjournalentry"),
            _item(_("Simulações de Estratégia"), "science", "calculators", "strategysimulation"),
            _item(_("Apostas Simuladas"), "model_training", "calculators", "simulatedbet"),
        ],
    },
    {
        "title": _("Motor de Previsão"),
        "icon": "insights",
        "collapsible": True,
        "items": [
            _item(_("Configuração"), "tune", "predictions", "predictionsettings"),
            _item(_("Versões do Modelo"), "history_edu", "predictions", "modelversion"),
            _item(_("Previsões Registradas"), "fact_check", "predictions", "predictionlog"),
            _item(_("Perfis de Calibração"), "balance", "predictions", "calibrationprofile"),
            _item(_("Ajustes por Escopo"), "adjust", "predictions", "calibrationscopeconfig"),
            _item(_("Faixas de Odds"), "linear_scale", "predictions", "oddsbandconfig"),
            _item(_("Mapeamento de Mercados"), "compare_arrows", "predictions", "predictionmarketmapping"),
        ],
    },
    {
        "title": _("Social e Gamificação"),
        "icon": "groups",
        "collapsible": True,
        "items": [
            _item(_("Estatísticas de Usuário"), "leaderboard", "social", "userstats"),
            _item(_("Eventos de XP"), "bolt", "social", "xpevent"),
            _item(_("Conquistas"), "workspace_premium", "social", "achievement"),
            _item(_("Conquistas Desbloqueadas"), "star", "social", "userachievement"),
            _item(_("Feed de Atividades"), "dynamic_feed", "social", "activityevent"),
            _item(_("Relações (seguir/bloquear)"), "person_add", "social", "userrelation"),
            _item(_("Notificações"), "notifications", "social", "notification"),
            _item(_("Comentários"), "forum", "social", "comment"),
        ],
    },
    {
        "title": _("Bolões"),
        "icon": "casino",
        "collapsible": True,
        "items": [
            _item(_("Bolões"), "casino", "boloes", "bolao"),
            _item(_("Partidas do Bolão"), "sports_soccer", "boloes", "bolaomatch"),
            _item(_("Participantes"), "groups", "boloes", "bolaoparticipant"),
            _item(_("Palpites"), "how_to_vote", "boloes", "bolaoprediction"),
        ],
    },
    {
        "title": _("Liga Geográfica"),
        "icon": "emoji_events",
        "collapsible": True,
        "items": [
            _item(_("Divisões"), "stairs", "liga", "ligadivisao"),
            _item(_("Configuração Global"), "settings", "liga", "ligaconfigglobal"),
            _item(_("Temporadas"), "event", "liga", "ligatemporada"),
            _item(_("Grupos"), "groups_2", "liga", "ligagrupo"),
            _item(_("Membros dos Grupos"), "leaderboard", "liga", "ligagrupomembro"),
            _item(_("Posição Atual"), "my_location", "liga", "ligamembroatual"),
            _item(_("Histórico de Movimentação"), "swap_vert", "liga", "ligahistoricomovimentacao"),
            _item(_("Títulos"), "trophy", "liga", "ligatitulo"),
            _item(_("Recordes"), "military_tech", "liga", "ligarecord"),
            _item(_("Recompensas"), "redeem", "liga", "ligarecompensa"),
        ],
    },
    {
        "title": _("Cobrança e Loja"),
        "icon": "payments",
        "collapsible": True,
        "items": [
            _item(_("Planos"), "workspace_premium", "billing", "plan"),
            _item(_("Assinaturas"), "credit_card", "billing", "subscription"),
            _item(_("Produtos da Loja"), "shopping_bag", "billing", "storeproduct"),
            _item(_("Pedidos"), "receipt_long", "billing", "storeorder"),
            _item(_("Carteiras Tackle"), "account_balance_wallet", "billing", "usertackle"),
            _item(_("Transações Tackle"), "swap_horiz", "billing", "tackletransaction"),
        ],
    },
    {
        "title": _("Análises Internas"),
        "icon": "checklist",
        "collapsible": True,
        "items": [
            _item(_("Consultas Salvas"), "saved_search", "analytics", "analyticssavedquery"),
            _item(_("Histórico de Consultas"), "history", "analytics", "analyticsqueryhistory"),
            _item(_("Itens de Checklist"), "checklist", "analytics", "checklistitem"),
            _item(_("Regras de Alerta"), "notifications_active", "analytics", "alertrule"),
            _item(_("Notas de Partida"), "sticky_note_2", "analytics", "matchnote"),
        ],
    },
    {
        "title": _("Sistema"),
        "icon": "admin_panel_settings",
        "collapsible": True,
        "items": [
            _item(_("Grupos de Permissão"), "shield_person", "auth", "group"),
        ],
    },
]
