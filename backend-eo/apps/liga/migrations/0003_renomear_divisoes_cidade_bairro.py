"""
Renomeia os nomes de exibição das divisões seedadas em `0002_seed_divisoes`:
"Bairro" → "Domicílio" e "Municipal" → "Microrregião". Os `codigo`/`nivel`
(identificadores internos, usados por `services.py` pra navegar entre
divisões) NÃO mudam — só o `nome` que aparece pra usuário/staff.
"""
from django.db import migrations

RENOMEIA = [
    ("bairro", "Domicílio"),
    ("municipal", "Microrregião"),
]


def renomear(apps, schema_editor):
    LigaDivisao = apps.get_model("liga", "LigaDivisao")
    for codigo, novo_nome in RENOMEIA:
        LigaDivisao.objects.filter(codigo=codigo).update(nome=novo_nome)


def reverter(apps, schema_editor):
    LigaDivisao = apps.get_model("liga", "LigaDivisao")
    LigaDivisao.objects.filter(codigo="bairro").update(nome="Bairro")
    LigaDivisao.objects.filter(codigo="municipal").update(nome="Municipal")


class Migration(migrations.Migration):
    dependencies = [
        ("liga", "0002_seed_divisoes"),
    ]

    operations = [
        migrations.RunPython(renomear, reverter),
    ]
