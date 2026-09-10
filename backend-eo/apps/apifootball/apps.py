from django.apps import AppConfig


class ApiFootballConfig(AppConfig):
    """
    App `apifootball`: consome a api-football (https://www.api-football.com)
    como fonte de classificação, partidas e artilheiros da tela de
    Estatísticas — no lugar do catálogo editável (`apps.catalog`) mantido à
    mão + scraper. O plano free permite só 100 requisições/dia, então tudo
    passa por um cache com TTL (`ApiCache`); a API só é chamada de novo
    quando o dado passa do prazo ou um admin força um refresh.
    """

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.apifootball"
    label = "apifootball"
    verbose_name = "Dados Esportivos (api-football)"
