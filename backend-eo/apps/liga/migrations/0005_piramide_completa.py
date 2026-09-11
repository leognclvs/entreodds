"""
Substitui as 5 divisões "uma por nível" (seed inicial, `0002_seed_divisoes`)
pela pirâmide completa: cada nível geográfico agora tem VÁRIAS divisões
(sub-níveis, do mais fácil ao mais difícil), exatamente como definido pelo
produto — ver `apps.liga.services._divisao_acima`/`_divisao_abaixo`
(corrigidas nesta mesma leva pra subir/descer DENTRO do nível, não só entre
níveis geográficos).

25 divisões, 5 por nível (`nome`, `codigo`, `ordem` dentro do nível,
`max_participantes_por_grupo`, `vagas_promocao`, `vagas_rebaixamento`):

  Domicílio:   Liga Bairro IV(1000/80/0) → III(20/5/10) → II(20/5/10) → I(20/4/10) → Elite(20/4/8)
  Microrregião: Liga Municipal III(20/4/4) → II(20/4/5) → I(20/4/8) → Elite(20/4/8) → Master(20/4/8)
  Regional:    Liga Regional III(20/4/4) → II(20/4/5) → I(20/4/8) → Elite(20/4/8) → Master(20/4/8)
  Estadual:    Liga Estadual III(20/4/4) → II(20/4/5) → I(20/4/8) → Elite(20/4/8) → Master(20/4/8)
  Nacional:    Série E(20/3/9) → D(20/2/6) → C(20/2/3) → B(20/2/4) → A(20/0/4)

`min_participantes_para_abrir_grupo` não vem da tabela do produto — mantido
no padrão anterior (6). `rebaixa_para_origem` fica `False` em todas: com a
pirâmide completa sempre existe uma divisão abaixo (até a mais baixa,
"Liga Bairro IV", que não tem `vagas_rebaixamento`, então nunca precisa de
fallback).

Defensivo: apaga QUALQUER divisão que não seja uma das 25 novas — não só as
5 do seed antigo (`bairro`/`municipal`/`regional`/`estadual`/`nacional`),
mas também divisões de teste criadas manualmente pela tela admin antes desta
migração (ex.: alguém criou "Liga Araucária IV" com `ordem=5` no nível
`bairro` — colidiria com a "Liga Bairro Elite" nova, que também é
`ordem=5`). Só apaga se nenhum `LigaGrupo`/`LigaMembroAtual` ainda a
referencia (`on_delete=PROTECT` — apagar com referência levantaria erro
sozinho; aqui só pula e avisa, pra não travar o deploy).
"""
from django.db import migrations

# (nivel, codigo, nome, ordem, max_participantes_por_grupo, vagas_promocao, vagas_rebaixamento)
NOVAS_DIVISOES = [
    ("bairro", "liga-bairro-iv", "Liga Bairro IV", 1, 1000, 80, 0),
    ("bairro", "liga-bairro-iii", "Liga Bairro III", 2, 20, 5, 10),
    ("bairro", "liga-bairro-ii", "Liga Bairro II", 3, 20, 5, 10),
    ("bairro", "liga-bairro-i", "Liga Bairro I", 4, 20, 4, 10),
    ("bairro", "liga-bairro-elite", "Liga Bairro Elite", 5, 20, 4, 8),
    ("cidade", "liga-municipal-iii", "Liga Municipal III", 1, 20, 4, 4),
    ("cidade", "liga-municipal-ii", "Liga Municipal II", 2, 20, 4, 5),
    ("cidade", "liga-municipal-i", "Liga Municipal I", 3, 20, 4, 8),
    ("cidade", "liga-municipal-elite", "Liga Municipal Elite", 4, 20, 4, 8),
    ("cidade", "liga-municipal-master", "Liga Municipal Master", 5, 20, 4, 8),
    ("regional", "liga-regional-iii", "Liga Regional III", 1, 20, 4, 4),
    ("regional", "liga-regional-ii", "Liga Regional II", 2, 20, 4, 5),
    ("regional", "liga-regional-i", "Liga Regional I", 3, 20, 4, 8),
    ("regional", "liga-regional-elite", "Liga Regional Elite", 4, 20, 4, 8),
    ("regional", "liga-regional-master", "Liga Regional Master", 5, 20, 4, 8),
    ("estadual", "liga-estadual-iii", "Liga Estadual III", 1, 20, 4, 4),
    ("estadual", "liga-estadual-ii", "Liga Estadual II", 2, 20, 4, 5),
    ("estadual", "liga-estadual-i", "Liga Estadual I", 3, 20, 4, 8),
    ("estadual", "liga-estadual-elite", "Liga Estadual Elite", 4, 20, 4, 8),
    ("estadual", "liga-estadual-master", "Liga Estadual Master", 5, 20, 4, 8),
    ("nacional", "serie-e", "Série E", 1, 20, 3, 9),
    ("nacional", "serie-d", "Série D", 2, 20, 2, 6),
    ("nacional", "serie-c", "Série C", 3, 20, 2, 3),
    ("nacional", "serie-b", "Série B", 4, 20, 2, 4),
    ("nacional", "serie-a", "Série A", 5, 20, 0, 4),
]


def preencher_piramide(apps, schema_editor):
    LigaDivisao = apps.get_model("liga", "LigaDivisao")
    LigaDivisaoConfig = apps.get_model("liga", "LigaDivisaoConfig")
    LigaGrupo = apps.get_model("liga", "LigaGrupo")
    LigaMembroAtual = apps.get_model("liga", "LigaMembroAtual")

    novos_codigos = {codigo for _, codigo, *_ in NOVAS_DIVISOES}

    # Limpa toda divisão que NÃO for uma das 25 novas — seed antigo de
    # 1-por-nível ou qualquer divisão de teste que já tenha sido criada pela
    # tela admin e esteja ocupando um slot (nível, ordem) que a pirâmide
    # nova precisa.
    for divisao in LigaDivisao.objects.exclude(codigo__in=novos_codigos):
        em_uso = LigaGrupo.objects.filter(divisao=divisao).exists() or LigaMembroAtual.objects.filter(divisao=divisao).exists()
        if em_uso:
            print(f"  ! divisão '{divisao.codigo}' ({divisao.nome}) tem grupo/membro — NÃO apagada, ajuste manual necessário.")
            continue
        divisao.delete()  # cascade apaga a LigaDivisaoConfig junto (OneToOne)

    for nivel, codigo, nome, ordem, max_grupo, vagas_promo, vagas_rebaixa in NOVAS_DIVISOES:
        divisao, _ = LigaDivisao.objects.get_or_create(codigo=codigo, defaults={"nivel": nivel, "nome": nome, "ordem": ordem})
        LigaDivisaoConfig.objects.get_or_create(
            divisao=divisao,
            defaults={
                "max_participantes_por_grupo": max_grupo,
                "min_participantes_para_abrir_grupo": 6,
                "vagas_promocao": vagas_promo,
                "vagas_rebaixamento": vagas_rebaixa,
                "rebaixa_para_origem": False,
                "rebaixa_origem_apenas_fim_temporada": True,
                "criterio_desempate": ["pontos", "vitorias", "total_previsoes"],
            },
        )


def reverter(apps, schema_editor):
    LigaDivisao = apps.get_model("liga", "LigaDivisao")
    LigaDivisao.objects.filter(codigo__in=[c for _, c, *_ in NOVAS_DIVISOES]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("liga", "0004_alter_ligadivisao_nivel"),
    ]

    operations = [
        migrations.RunPython(preencher_piramide, reverter),
    ]
