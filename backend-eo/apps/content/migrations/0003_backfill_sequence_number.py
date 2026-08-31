"""
Preenche `sequence_number` dos artigos de Notícia/Análise já existentes
(criados antes deste campo existir), na ordem em que foram criados —
mesma regra usada por `Article.save()` daqui pra frente. Estatísticas/Odds
ficam com `sequence_number=None` (não usam a URL nova).
"""

from django.db import migrations
from django.utils.text import slugify


def slug_competicao(competition):
    return slugify(competition) if competition else "geral"


def preencher(apps, schema_editor):
    Article = apps.get_model("content", "Article")
    contadores = {}
    qs = Article.objects.filter(category__in=["noticia", "analise"]).order_by("created_at")
    for artigo in qs:
        chave = (artigo.category, slug_competicao(artigo.competition))
        contadores[chave] = contadores.get(chave, 0) + 1
        artigo.sequence_number = contadores[chave]
        artigo.save(update_fields=["sequence_number"])


def reverter(apps, schema_editor):
    Article = apps.get_model("content", "Article")
    Article.objects.update(sequence_number=None)


class Migration(migrations.Migration):

    dependencies = [
        ("content", "0002_article_sequence_number"),
    ]

    operations = [
        migrations.RunPython(preencher, reverter),
    ]
