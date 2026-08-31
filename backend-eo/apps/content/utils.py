"""Helpers pequenos compartilhados por `models.py`/`serializers.py`/`views.py` do app `content`."""

from django.utils.text import slugify


def slug_competicao(competition: str) -> str:
    """
    Slug estável de uma competição digitada livremente (`Article.competition`),
    usado tanto para agrupar a numeração sequencial de notícias/análises
    quanto para montar/reconhecer a URL bonita `football/{categoria}/
    {competicao}/{n}`. Artigos sem competição definida caem no grupo
    genérico "geral" (em vez de string vazia, que não formaria uma URL
    válida).
    """
    return slugify(competition) if competition else "geral"
