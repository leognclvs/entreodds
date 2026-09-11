"""
Desfaz a migração 0003 — o usuário pediu pra tirar a geografia do Paraná
gerada automaticamente a partir do IBGE e vai criar essa parte manualmente
pela tela admin. Apaga o Estado "PR" (cascade leva junto Regionais e
Microrregiões criadas por 0003) se ele ainda existir com esse conteúdo.
"""

from django.db import migrations


def remover(apps, schema_editor):
    GeoEstado = apps.get_model("geo", "GeoEstado")
    GeoEstado.objects.filter(codigo="PR", pais__codigo="BR").delete()


def reverter(apps, schema_editor):
    # Sem volta automática — se precisar, rode a migração 0003 de novo manualmente.
    pass


class Migration(migrations.Migration):
    dependencies = [
        ("geo", "0003_seed_geografia_parana"),
    ]

    operations = [
        migrations.RunPython(remover, reverter),
    ]
