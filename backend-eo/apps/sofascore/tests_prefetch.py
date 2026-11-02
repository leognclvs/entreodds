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
