"""
`PublicPrediction` deixa de referenciar `apps.catalog.Match` (aposentado) e
passa a guardar a partida como dado copiado da SportMonks — mesmo espírito
de `apps.boloes.BolaoMatch`. Sem dado real pra migrar (a tabela estava
praticamente vazia), então não tem passo de backfill.
"""
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("calculators", "0001_initial"),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name="publicprediction",
            name="public_prediction_unico",
        ),
        migrations.RemoveIndex(
            model_name="publicprediction",
            name="calculators_match_i_732d9b_idx",
        ),
        migrations.RemoveField(
            model_name="publicprediction",
            name="match",
        ),
        migrations.AddField(
            model_name="publicprediction",
            name="sm_fixture_id",
            field=models.CharField(default="", help_text="ID da partida na SportMonks (apps.sportmonks) — não é FK.", max_length=40),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="publicprediction",
            name="home_team_name",
            field=models.CharField(default="", max_length=150),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="publicprediction",
            name="away_team_name",
            field=models.CharField(default="", max_length=150),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="publicprediction",
            name="match_date",
            field=models.DateTimeField(default="2026-01-01T00:00:00Z", help_text="Horário do jogo (UTC) no momento do palpite — usado pra impedir palpite em jogo já começado."),
            preserve_default=False,
        ),
        migrations.AlterField(
            model_name="publicprediction",
            name="market_id_legado",
            field=models.CharField(db_column="market_id", help_text="Identificador do mercado (ex.: id do mercado de previsão da SportMonks).", max_length=100),
        ),
        migrations.AddIndex(
            model_name="publicprediction",
            index=models.Index(fields=["sm_fixture_id"], name="calculators_sm_fixture_idx"),
        ),
        migrations.AddConstraint(
            model_name="publicprediction",
            constraint=models.UniqueConstraint(fields=("user", "sm_fixture_id", "market_id_legado", "outcome_label"), name="public_prediction_unico"),
        ),
    ]
