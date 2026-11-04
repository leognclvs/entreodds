"""Calibração do modelo de torneios (grupos + mata-mata) nas temporadas já encerradas.

Para cada confronto decidido, recalcula a probabilidade ORIGINAL (só com o que se sabia antes do primeiro jogo) e compara com
quem avançou. Funciona com qualquer temporada cadastrada e coletada dos campeonatos com perfil em `tournament_forecast.PROFILES`:
ao baixar temporadas anteriores, basta rodar de novo — as novas entram sozinhas no resumo.

    python manage.py backtest_forecast                 # todas as temporadas dos campeonatos com perfil
    python manage.py backtest_forecast --tournament 382
    python manage.py backtest_forecast --json out.json
"""
import json

from django.core.management.base import BaseCommand

from apps.sofascore.models import TrackedLeague
from apps.sofascore.tournament_forecast import PROFILES, backtest, calibration_rows, summarize_calibration


class Command(BaseCommand):
    help = "Mede a calibração das probabilidades de torneios nas temporadas encerradas (Brier, log-loss, faixas de confiança)."

    def add_arguments(self, parser):
        parser.add_argument("--tournament", nargs="*", type=int, help="IDs de campeonato do Sofascore (padrão: todos com perfil).")
        parser.add_argument("--simulations", type=int, default=1500)
        parser.add_argument("--json", help="Grava o resumo neste arquivo JSON.")

    def handle(self, *args, **options):
        ids = options["tournament"] or sorted(PROFILES)
        leagues = TrackedLeague.objects.filter(tournament_id__in=ids).order_by("tournament_id", "-season_id")
        everything, report = [], []
        for league in leagues:
            rows = calibration_rows(league, options["simulations"])
            if not rows:
                self.stdout.write(f"{league.name} {league.season_label}: sem confrontos decididos (temporada em andamento ou sem dados).")
                continue
            summary = summarize_calibration(rows)
            season = backtest(league, simulations=options["simulations"])
            everything += rows
            report.append(dict(league=league.name, season=league.season_label, ties=summary, checkpoints=season.get("report")))
            self.stdout.write(f"{league.name} {league.season_label}: {summary['n']} confrontos · Brier {summary['brier']:.3f} · log-loss {summary['log_loss']:.3f}")
            for point in season.get("report", []):
                self.stdout.write(f"    ponto {point['point']!s:>3}: campeão {point['champion']} com {point['champion_probability']:.1%} · Brier médio {point['brier_mean']:.4f}")
        if not everything:
            self.stdout.write("Nenhuma temporada encerrada para avaliar.")
            return
        total = summarize_calibration(everything)
        self.stdout.write(self.style.SUCCESS(
            f"\nTOTAL: {total['n']} confrontos · Brier {total['brier']:.3f} · log-loss {total['log_loss']:.3f} "
            f"(referência de quem chuta 50%: Brier 0,250 · log-loss 0,693)"))
        self.stdout.write("Faixa da probabilidade original → frequência real de avanço:")
        for bucket in total["bins"]:
            if bucket["n"]:
                self.stdout.write(f"    {bucket['low']:.0%}–{bucket['high']:.0%}: previsto {bucket['mean_p']:.0%} · real {bucket['rate']:.0%} (n={bucket['n']})")
        if total["n"] < 100:
            self.stdout.write("Amostra pequena: use como sinal, não como prova de calibração.")
        if options["json"]:
            with open(options["json"], "w", encoding="utf8") as handle:
                json.dump(dict(total=total, seasons=report), handle, ensure_ascii=False, indent=2, default=str)
