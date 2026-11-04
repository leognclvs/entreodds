import time
from django.core.management.base import BaseCommand
from django.db import close_old_connections
from apps.studio.worker import process_sports_features


class Command(BaseCommand):
    help = 'Atualiza alertas esportivos e a Liga gratuita (sem prêmios econômicos).'

    def add_arguments(self, parser):
        parser.add_argument('--once', action='store_true')

    def handle(self, *args, **options):
        while True:
            close_old_connections()
            process_sports_features()
            if options['once']:
                return
            time.sleep(30)
