"""Migração de dados: semeia os planos Gratuito/Premium e suas features iniciais (réplica do seed SQL original)."""

from django.db import migrations

PLANS = [
    {"name": "Gratuito", "slug": "free", "price_cents": 0, "sort_order": 0},
    {"name": "Premium", "slug": "premium", "price_cents": 1990, "sort_order": 1},
]

# (slug do plano, feature_key, enabled, limit_value, metadata)
FEATURES = [
    ("free", "ads", True, None, {}),
    ("free", "exclusive_pools", False, None, {}),
    ("free", "bet_journal", True, 10, {}),
    ("free", "strategy_simulator", True, 3, {"methods": ["fixed"]}),
    ("free", "create_bolao", False, None, {}),
    ("premium", "ads", False, None, {}),
    ("premium", "exclusive_pools", True, None, {}),
    ("premium", "bet_journal", True, None, {}),
    ("premium", "strategy_simulator", True, None, {"methods": ["fixed", "percentage", "kelly", "martingale"]}),
    ("premium", "create_bolao", True, None, {}),
]


def seed_dados(apps, schema_editor):
    Plan = apps.get_model("billing", "Plan")
    PlanFeature = apps.get_model("billing", "PlanFeature")

    planos_por_slug = {}
    for dados in PLANS:
        plano, _created = Plan.objects.get_or_create(slug=dados["slug"], defaults=dados)
        planos_por_slug[dados["slug"]] = plano

    for slug, feature_key, enabled, limit_value, metadata in FEATURES:
        PlanFeature.objects.get_or_create(
            plan=planos_por_slug[slug], feature_key=feature_key,
            defaults={"enabled": enabled, "limit_value": limit_value, "metadata": metadata},
        )


def remover_seed(apps, schema_editor):
    Plan = apps.get_model("billing", "Plan")
    Plan.objects.filter(slug__in=[p["slug"] for p in PLANS]).delete()


class Migration(migrations.Migration):
    dependencies = [("billing", "0001_initial")]
    operations = [migrations.RunPython(seed_dados, remover_seed)]
