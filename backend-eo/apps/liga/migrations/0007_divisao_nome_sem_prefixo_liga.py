"""
Renomeia as divisões (`LigaDivisao.nome`) para tirar o prefixo "Liga " —
"Liga Bairro IV" vira "Bairro IV" etc. O nome com "Liga " na frente estava
confundindo: dava a entender que cada linha da tela de admin era UMA liga
específica (só existiria uma "Liga Bairro IV" no sistema todo), quando na
verdade é uma CLASSIFICAÇÃO compartilhada por várias ligas reais e
concretas — uma por domicílio/cidade/região (ex.: dentro de "Bairro IV"
existem "Liga Araucária IV", "Liga Curitiba IV", "Liga São Paulo IV"...).
O nome completo da liga real agora é montado dinamicamente por
`apps.liga.models.nome_liga_completo` (classificação + geografia), exposto
como `nome_liga` em `LigaGrupoSerializer`/`LigaMembroAtualSerializer`.

Nível `nacional` (Série E...A) não muda — nunca teve prefixo "Liga" e não
tem recorte geográfico: a classificação já É a liga real (só existe uma
Série A no sistema todo).
"""

from django.db import migrations


def remover_prefixo(apps, schema_editor):
    LigaDivisao = apps.get_model("liga", "LigaDivisao")
    for divisao in LigaDivisao.objects.filter(nome__istartswith="Liga "):
        divisao.nome = divisao.nome[len("Liga "):]
        divisao.save(update_fields=["nome"])


def reverter(apps, schema_editor):
    LigaDivisao = apps.get_model("liga", "LigaDivisao")
    for divisao in LigaDivisao.objects.exclude(nivel="nacional"):
        if not divisao.nome.startswith("Liga "):
            divisao.nome = f"Liga {divisao.nome}"
            divisao.save(update_fields=["nome"])


class Migration(migrations.Migration):
    dependencies = [
        ("liga", "0006_alter_ligaconfigglobal_formula_pontos"),
    ]

    operations = [
        migrations.RunPython(remover_prefixo, reverter),
    ]
