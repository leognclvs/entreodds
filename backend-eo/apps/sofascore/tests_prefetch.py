from unittest.mock import patch

from django.test import SimpleTestCase

from . import public_pages as pages
from .sync import MatchPrefetcher

SUFFIXES = ["statistics", "lineups"]


def finished():
    return {"status": {"type": "finished"}}


class MatchPrefetcherTests(SimpleTestCase):
    def test_finished_match_downloads_event_and_every_extra_in_order(self):
        calls = []
        with patch("apps.sofascore.client.load_event", side_effect=lambda eid: calls.append(("event", eid)) or finished()), \
                patch("apps.sofascore.json_client.read", side_effect=lambda path: calls.append(path) or {"ok": path}):
            prefetch = MatchPrefetcher(SUFFIXES)
            try:
                got = prefetch.result(7)
            finally:
                prefetch.close()
        self.assertEqual(calls, [("event", 7), "/event/7/statistics", "/event/7/lineups"])
        self.assertEqual(got.replay("lineups"), {"ok": "/event/7/lineups"})

    def test_unfinished_match_only_downloads_the_event(self):
        with patch("apps.sofascore.client.load_event", return_value={"status": {"type": "notstarted"}}), \
                patch("apps.sofascore.json_client.read") as read:
            prefetch = MatchPrefetcher(SUFFIXES)
            try:
                got = prefetch.result(8)
            finally:
                prefetch.close()
        read.assert_not_called()
        self.assertEqual(got.replay("event")["status"]["type"], "notstarted")

    def test_unavailable_is_replayed_for_the_collector_and_other_extras_continue(self):
        def read(path):
            if path.endswith("statistics"):
                raise pages.Unavailable("sem estatísticas")
            return {"lineups": True}
        with patch("apps.sofascore.client.load_event", return_value=finished()), patch("apps.sofascore.json_client.read", side_effect=read):
            prefetch = MatchPrefetcher(SUFFIXES)
            try:
                got = prefetch.result(9)
            finally:
                prefetch.close()
        with self.assertRaises(pages.Unavailable):
            got.replay("statistics")
        self.assertEqual(got.replay("lineups"), {"lineups": True})

    def test_block_stops_all_further_requests(self):
        with patch("apps.sofascore.client.load_event", return_value=finished()) as load, \
                patch("apps.sofascore.json_client.read", side_effect=pages.PageBlocked("403")) as read:
            prefetch = MatchPrefetcher(SUFFIXES)
            try:
                first = prefetch.result(1)
                second = prefetch.result(2)  # a próxima partida não deve nem tentar
            finally:
                prefetch.close()
        self.assertEqual(read.call_count, 1)
        self.assertEqual(load.call_count, 1)
        for got in (first, second):
            with self.assertRaises(pages.PageBlocked):
                got.replay("event" if got is second else "statistics")


from django.test import TestCase

from .models import SyncRun, TrackedLeague
from .sync import Collector


class PlannedTotalTests(TestCase):
    def test_announced_total_does_not_grow_while_planned_resources_run(self):
        league = TrackedLeague.objects.create(tournament_id=17, season_id=96668, name="Premier League", slug="pl")
        collector = Collector(SyncRun.objects.create(league=league))
        collector.expect(3)
        self.assertEqual(collector.run.total, 3)
        for i in range(3):
            collector.resource("teste", f"k{i}", lambda: {"ok": True}, "test")
        self.assertEqual((collector.run.total, collector.run.progress, collector.planned), (3, 3, 0))
        collector.resource("teste", "extra", lambda: {"ok": True}, "test")  # fora do previsto: o total acompanha
        self.assertEqual((collector.run.total, collector.progress), (4, 4))


from django.test import override_settings

from . import transform


class CompetitionNameOverrideTests(SimpleTestCase):
    @override_settings(COMPETITION_NAME_OVERRIDES={325: "Brasileirão Série A"})
    def test_display_name_comes_from_override_and_falls_back_to_source(self):
        brasil = {"name": "Campeonato Brasileiro Série A", "uniqueTournament": {"id": 325}}
        outro = {"name": "Premier League", "uniqueTournament": {"id": 17}}
        self.assertEqual(transform._competition_name(brasil), "Brasileirão Série A")
        self.assertEqual(transform._competition_name(outro), "Premier League")
