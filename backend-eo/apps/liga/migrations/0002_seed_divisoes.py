"""
Popula as 5 divisões-base da Liga (uma por nível: Bairro → Municipal →
Regional → Estadual → Nacional), com sua config de promoção/rebaixamento.

Sem isso, o app `liga` fica com models e regras prontos mas nenhum dado —
`services.formar_grupos` devolve 0 usuários alocados (não acha nenhuma
LigaDivisao nivel="bairro" para começar ninguém) e a Liga fica inutilizável
mesmo com usuários já tendo definido a origem geográfica.

Nota de design: o motor de promoção (`services._divisao_acima`/`_divisao_abaixo`)
transita ENTRE NÍVEIS (bairro→cidade→regional→estadual→nacional), sempre
pegando a divisão de menor `ordem` do nível de destino — não modela
sub-divisões dentro de um mesmo nível (tipo "Bairro Elite/I/II/III/IV" do
projeto original). Por isso este seed cria exatamente UMA divisão por
nível: criar mais de uma por nível funcionaria para exibição, mas o motor
de promoção automática só enxergaria a primeira (`order_by("ordem").first()`),
então extras ficariam "mortas" do ponto de vista do processamento de fim de
temporada.

`rebaixa_para_origem=True` em todo nível acima de "bairro": rebaixar de
Municipal/Regional/Estadual/Nacional não tem "uma próxima divisão única"
óbvia (o "bairro de baixo" depende de qual bairro é a origem de cada
usuário) — por isso volta direto pro nível Bairro (ver
`services.processar_fim_temporada`), em vez de tentar achar uma divisão
"abaixo" que não faz sentido ter uma só.
"""
from django.db import migrations


def seed_divisoes(apps, schema_editor):
    LigaDivisao = apps.get_model("liga", "LigaDivisao")
    LigaDivisaoConfig = apps.get_model("liga", "LigaDivisaoConfig")

    # (nivel, codigo, nome, vagas_promocao, vagas_rebaixamento, rebaixa_para_origem)
    NIVEIS = [
        ("bairro", "bairro", "Bairro", 2, 0, False),
        ("cidade", "municipal", "Municipal", 2, 2, True),
        ("regional", "regional", "Regional", 2, 2, True),
        ("estadual", "estadual", "Estadual", 2, 2, True),
        ("nacional", "nacional", "Nacional", 0, 2, True),
    ]

    for nivel, codigo, nome, vagas_promocao, vagas_rebaixamento, rebaixa_para_origem in NIVEIS:
        divisao, _created = LigaDivisao.objects.get_or_create(
            nivel=nivel, codigo=codigo, defaults={"nome": nome, "ordem": 0},
        )
        LigaDivisaoConfig.objects.get_or_create(
            divisao=divisao,
            defaults={
                "max_participantes_por_grupo": 20,
                "min_participantes_para_abrir_grupo": 6,
                "vagas_promocao": vagas_promocao,
                "vagas_rebaixamento": vagas_rebaixamento,
                "rebaixa_para_origem": rebaixa_para_origem,
                "rebaixa_origem_apenas_fim_temporada": True,
                "criterio_desempate": ["pontos", "vitorias", "total_previsoes"],
            },
        )


def remover_divisoes(apps, schema_editor):
    LigaDivisao = apps.get_model("liga", "LigaDivisao")
    LigaDivisao.objects.filter(
        codigo__in=["bairro", "municipal", "regional", "estadual", "nacional"],
    ).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("liga", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_divisoes, remover_divisoes),
    ]
