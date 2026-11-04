from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("sofascore", "0003_catalogimportstate")]

    operations = [
        migrations.AddField(
            model_name="trackedleague",
            name="sync_daily_time",
            field=models.TimeField(
                blank=True, null=True,
                help_text="Horário fixo (fuso do site) da atualização diária. Se preenchido, vale no lugar do intervalo em minutos.",
            ),
        ),
    ]
