"""
Comando de management: processa o fim da temporada ATIVA da Liga (promoção/
rebaixamento/títulos/recompensas — ver `apps.liga.services.processar_fim_temporada`).

Uso manual:

    python manage.py processar_fim_temporada_liga

Em produção, este comando deveria ser agendado para rodar automaticamente
no horário configurado em `LigaConfigGlobal.horario_movimentacao_diaria`
(ver README — Celery beat ou um cron do sistema operacional chamando
`python manage.py processar_fim_temporada_liga` são as duas formas mais
simples de fazer isso; nenhuma delas está conectada aqui, este comando só
faz o processamento em si, quando chamado).
"""

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.liga.models import LigaTemporada, LigaTemporadaStatus
from apps.liga.services import processar_fim_temporada


class Command(BaseCommand):
    help = "Processa o fim da temporada ativa da Liga, se a data de término já passou."

    def handle(self, *args, **options):
        temporada = LigaTemporada.objects.filter(status=LigaTemporadaStatus.ATIVA).order_by("-numero").first()
        if temporada is None:
            self.stdout.write(self.style.WARNING("Nenhuma temporada ativa encontrada."))
            return

        if temporada.data_fim > timezone.now():
            self.stdout.write(f"Temporada {temporada.numero} ainda não terminou (termina em {temporada.data_fim}).")
            return

        resultado = processar_fim_temporada(temporada)
        self.stdout.write(self.style.SUCCESS(
            f"Temporada {temporada.numero} processada: "
            f"{resultado['grupos_processados']} grupos, {resultado['recompensas']} recompensas concedidas."
        ))
