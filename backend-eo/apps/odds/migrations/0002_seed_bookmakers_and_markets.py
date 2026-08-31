"""
Migração DE DADOS (não de schema): popula o catálogo inicial de casas de
apostas e mercados/seleções, réplica dos `INSERT ... ON CONFLICT DO NOTHING`
do seed original em SQL.

Diferente de uma migração normal (que altera a ESTRUTURA das tabelas via
`operations = [migrations.CreateModel(...), ...]`), uma "migração de dados"
usa `migrations.RunPython` para rodar código Python arbitrário como parte do
histórico de migrações — assim, `python manage.py migrate` num banco novo já
deixa o catálogo básico pronto para uso, sem precisar de um passo manual
separado (`loaddata`, script avulso, etc.).

`RunPython` recebe duas funções: uma para aplicar (`seed_dados`) e uma para
reverter (`remover_seed`) — a segunda existe para que `migrate odds 0001`
(desfazer esta migração) seja possível sem deixar lixo no banco.
"""

from django.db import migrations


BOOKMAKERS = [
    {"name": "Bet365", "sort_order": 1},
    {"name": "Superbet", "sort_order": 2},
    {"name": "Pinnacle", "sort_order": 3},
]

# Cada entrada: (nome do mercado, ordem, [lista de seleções na ordem de exibição])
MARKETS = [
    ("Match Winner", 1, ["Casa", "Empate", "Fora"]),
    ("Dupla Chance", 2, ["Casa ou Empate", "Casa ou Fora", "Empate ou Fora"]),
    ("Empate Anula Aposta", 3, ["Casa", "Fora"]),
    ("Ambos Marcam", 4, ["Sim", "Não"]),
    ("Over/Under 0.5", 5, ["Over", "Under"]),
    ("Over/Under 1.5", 6, ["Over", "Under"]),
    ("Over/Under 2.5", 7, ["Over", "Under"]),
    ("Over/Under 3.5", 8, ["Over", "Under"]),
    ("Total Escanteios", 9, ["Over 9.5", "Under 9.5"]),
    ("Total Cartões", 10, ["Over 4.5", "Under 4.5"]),
    ("Handicap Asiático", 11, ["Casa -1.5", "Fora +1.5"]),
    ("Handicap Europeu", 12, ["Casa -1", "Empate", "Fora +1"]),
]


def seed_dados(apps, schema_editor):
    # `apps.get_model(...)` (parâmetro injetado pelo Django, não o pacote
    # `apps/` do projeto) pega a versão HISTÓRICA do model, exatamente como
    # ele era neste ponto do histórico de migrações — nunca importamos o
    # model "de verdade" (`from .models import Market`) dentro de uma
    # migração, porque o model real pode ganhar campos novos no futuro e
    # quebrar a repetição desta migração antiga num banco do zero.
    Bookmaker = apps.get_model("odds", "Bookmaker")
    Market = apps.get_model("odds", "Market")
    MarketSelection = apps.get_model("odds", "MarketSelection")

    for dados in BOOKMAKERS:
        Bookmaker.objects.get_or_create(name=dados["name"], defaults=dados)

    for nome, ordem, selecoes in MARKETS:
        market, _created = Market.objects.get_or_create(name=nome, defaults={"sort_order": ordem})
        for i, label in enumerate(selecoes, start=1):
            MarketSelection.objects.get_or_create(market=market, label=label, defaults={"sort_order": i})


def remover_seed(apps, schema_editor):
    Bookmaker = apps.get_model("odds", "Bookmaker")
    Market = apps.get_model("odds", "Market")

    Bookmaker.objects.filter(name__in=[b["name"] for b in BOOKMAKERS]).delete()
    Market.objects.filter(name__in=[m[0] for m in MARKETS]).delete()


class Migration(migrations.Migration):
    dependencies = [("odds", "0001_initial")]
    operations = [migrations.RunPython(seed_dados, remover_seed)]
