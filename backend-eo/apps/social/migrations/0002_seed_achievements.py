"""Migração de dados: semeia o catálogo inicial de conquistas (réplica do seed SQL original)."""

from django.db import migrations

ACHIEVEMENTS = [
    ("level_5", "Iniciante Dedicado", "Alcançou o nível 5", "Star", "bronze"),
    ("level_10", "Veterano", "Alcançou o nível 10", "Star", "prata"),
    ("level_25", "Especialista", "Alcançou o nível 25", "Star", "ouro"),
    ("level_50", "Lenda Viva", "Alcançou o nível 50", "Star", "platina"),
    ("streak_5", "Sequência Quente", "5 previsões corretas seguidas", "Flame", "prata"),
    ("streak_10", "Em Chamas", "10 previsões corretas seguidas", "Flame", "ouro"),
    ("predictions_1", "Primeiro Palpite", "Fez sua primeira previsão pública", "Target", "bronze"),
    ("predictions_10", "10 Previsões", "Completou 10 previsões públicas", "Target", "bronze"),
    ("predictions_50", "50 Previsões", "Completou 50 previsões públicas", "Target", "prata"),
    ("predictions_100", "100 Previsões", "Completou 100 previsões públicas", "Target", "ouro"),
    ("reputation_prata", "Categoria Prata", "Alcançou a categoria de reputação Prata", "Award", "prata"),
    ("reputation_ouro", "Categoria Ouro", "Alcançou a categoria de reputação Ouro", "Award", "ouro"),
    ("reputation_platina", "Categoria Platina", "Alcançou a categoria de reputação Platina", "Award", "platina"),
    ("reputation_diamante", "Categoria Diamante", "Alcançou a categoria de reputação Diamante", "Award", "diamante"),
    ("reputation_mestre", "Categoria Mestre", "Alcançou a categoria de reputação Mestre", "Award", "mestre"),
    ("reputation_elite", "Categoria Elite", "Alcançou a categoria de reputação Elite", "Award", "elite"),
    ("reputation_lendario", "Categoria Lendário", "Alcançou a categoria de reputação Lendário", "Award", "lendario"),
]


def seed_dados(apps, schema_editor):
    Achievement = apps.get_model("social", "Achievement")
    for code, name, description, icon, tier in ACHIEVEMENTS:
        Achievement.objects.get_or_create(code=code, defaults={"name": name, "description": description, "icon": icon, "tier": tier})


def remover_seed(apps, schema_editor):
    Achievement = apps.get_model("social", "Achievement")
    Achievement.objects.filter(code__in=[a[0] for a in ACHIEVEMENTS]).delete()


class Migration(migrations.Migration):
    dependencies = [("social", "0001_initial")]
    operations = [migrations.RunPython(seed_dados, remover_seed)]
