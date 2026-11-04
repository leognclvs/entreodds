from datetime import timedelta
from unittest.mock import patch
from types import SimpleNamespace
from django.test import TestCase, SimpleTestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIRequestFactory
from . import transform
from .models import ApiCache, TrackedLeague
from .live import refresh_live_scores, refresh_live_if_due, refresh_live_details, refresh_live_statuses, schedule_live_statuses, _pending_update, _store_header
from .public_pages import PageBlocked
from .views import LiveScoresView
from .live_details import refresh_fixture_resources, fixture_freshness


def event(eid=1, tournament=17, season=96668, state="inprogress"):
    return {"id": eid, "season": {"id": season}, "tournament": {"uniqueTournament": {"id": tournament}},
            "status": {"type": state, "code": 7}, "time": {"initial": 2700, "currentPeriodStartTimestamp": 10000},
            "homeTeam": {"id": 35, "name": "Home"}, "awayTeam": {"id": 38, "name": "Away"}, "homeScore": {"current": 2}, "awayScore": {"current": 1}}


class LiveClockTests(SimpleTestCase):
    def test_second_half_clock_accounts_for_the_period_not_the_kickoff(self):
        self.assertEqual(transform.live_clock(event(), now=10000 + 22 * 60), "67′")

    def test_first_half_added_time_and_interval(self):
        game = event()
        game["status"]["code"] = 6
        game["time"]["initial"] = 0
        self.assertEqual(transform.live_clock(game, now=10000 + 48 * 60), "45+3′")
        game["status"]["code"] = 31
        self.assertEqual(transform.live_clock(game, now=20000), "INT")

    def test_missing_period_clock_does_not_invent_minutes_from_kickoff(self):
        game = event()
        game["time"] = {}
        game["startTimestamp"] = 1
        self.assertEqual(transform.live_clock(game, now=20000), "AO VIVO")
        game["status"]["type"] = "finished"
        self.assertIsNone(transform.live_clock(game))


@override_settings(SOFASCORE_OFFLINE=True, CATALOG_ALLOWED_SEASONS=((17, 96668),))
class LiveScoresTests(TestCase):
    def setUp(self):
        TrackedLeague.objects.create(name="Premier League", tournament_id=17, season_id=96668, slug="premier")

    def test_global_live_response_is_filtered_before_it_can_be_persisted(self):
        from .json_client import read
        payload = {"events": [event(), event(2, season=1), event(3, tournament=325)]}
        with patch("apps.sofascore.json_client.requests.get", return_value=SimpleNamespace(status_code=200, json=lambda: payload)), patch("apps.sofascore.json_client.time.sleep"):
            result = read("/sport/football/events/live")
        self.assertEqual([game["id"] for game in result["events"]], [1])

    def test_invalid_live_response_cannot_be_treated_as_an_empty_success(self):
        from .json_client import read
        from .public_pages import Unavailable
        with patch("apps.sofascore.json_client.requests.get", return_value=SimpleNamespace(status_code=200, json=lambda: {"error": "unavailable"})), patch("apps.sofascore.json_client.time.sleep"):
            with self.assertRaises(Unavailable):
                read("/sport/football/events/live")

    def test_only_fresh_live_games_from_selected_season_reach_header(self):
        values = [event(), event(2, season=1), event(3, tournament=325), event(4, state="finished")]
        ApiCache.objects.create(cache_key="live", kind="live", payload=values, fetched_at=timezone.now())
        response = LiveScoresView.as_view()(APIRequestFactory().get("/"))
        self.assertEqual([m["id"] for m in response.data["data"]], ["1"])
        self.assertEqual(response.data["data"][0]["home_score"], 2)
        self.assertFalse(response.data["stale"])

    def test_missing_cache_is_empty_but_old_known_live_games_are_retained(self):
        response = LiveScoresView.as_view()(APIRequestFactory().get("/"))
        self.assertEqual(response.data["data"], [])
        ApiCache.objects.create(cache_key="live", kind="live", payload=[event()], fetched_at=timezone.now() - timedelta(minutes=2))
        response = LiveScoresView.as_view()(APIRequestFactory().get("/"))
        self.assertEqual([m['id'] for m in response.data['data']], ['1'])
        self.assertTrue(response.data["stale"])

    def test_refresh_persists_only_selected_events_and_empty_snapshot_retains_capsules(self):
        with patch("apps.sofascore.client.load_live_events", return_value=[event(), event(2, tournament=325)]), patch("apps.sofascore.live.project_cache") as project:
            self.assertEqual(len(refresh_live_scores()), 1)
            self.assertEqual(project.call_count, 1)
        self.assertFalse(ApiCache.objects.filter(cache_key="event:2").exists())
        with patch("apps.sofascore.client.load_live_events", return_value=[]):
            refresh_live_scores()
        self.assertEqual(ApiCache.objects.get(cache_key="live").payload[0]['id'], 1)
        self.assertTrue(ApiCache.objects.get(cache_key="live").payload[0]['_live_missing'])

    def test_missing_game_survives_restart_and_a_failed_status_request(self):
        old = timezone.now() - timedelta(hours=2)
        ApiCache.objects.create(cache_key='live', kind='live', payload=[event()], fetched_at=old)
        with patch('apps.sofascore.client.load_live_events', return_value=[]):
            refresh_live_scores(include_details=False)
        with patch('apps.sofascore.client.load_event', side_effect=PageBlocked('HTTP 403')):
            refresh_live_statuses()
        response = LiveScoresView.as_view()(APIRequestFactory().get('/'))
        self.assertEqual(len(response.data['data']), 1)
        self.assertEqual(response.data['data'][0]['home_score'], 2)
        self.assertEqual(ApiCache.objects.get(cache_key='live').payload[0]['_live_confirmed_at'], old.isoformat())

    def test_final_whistle_removes_capsule_without_waiting_for_heavy_details(self):
        ApiCache.objects.create(cache_key='live', kind='live', payload=[{**event(), '_live_missing': True}], fetched_at=timezone.now())
        with patch('apps.sofascore.client.load_event', return_value=event(state='finished')), patch('apps.sofascore.live.project_cache'):
            refresh_live_statuses()
        self.assertEqual(ApiCache.objects.get(cache_key='live').payload, [])
        self.assertEqual(ApiCache.objects.get(cache_key='live:pending-finish').payload['ids'], [1])

    def test_absent_but_still_running_game_is_refreshed_in_place(self):
        ApiCache.objects.create(cache_key='live', kind='live', payload=[{**event(), '_live_missing': True}], fetched_at=timezone.now())
        changed = event()
        changed['homeScore']['current'] = 3
        with patch('apps.sofascore.client.load_event', return_value=changed), patch('apps.sofascore.live.project_cache'):
            refresh_live_statuses()
        payload = ApiCache.objects.get(cache_key='live').payload
        self.assertEqual(payload[0]['homeScore']['current'], 3)
        self.assertFalse(payload[0]['_live_missing'])

    def test_expired_snapshot_freezes_last_known_clock_without_hiding_match(self):
        stamp = timezone.now() - timedelta(minutes=5)
        game = event()
        game['time']['currentPeriodStartTimestamp'] = stamp.timestamp() - 22 * 60
        ApiCache.objects.create(cache_key='live', kind='live', payload=[game], fetched_at=stamp)
        response = LiveScoresView.as_view()(APIRequestFactory().get('/'))
        self.assertEqual(response.data['data'][0]['live_time'], '67′')

    def test_refresh_interval_is_ten_seconds(self):
        ApiCache.objects.create(cache_key='live:attempt', kind='live_status', payload={'ok': True}, fetched_at=timezone.now()-timedelta(seconds=11))
        with patch('apps.sofascore.live.refresh_live_scores', return_value=[]) as load:
            refresh_live_if_due(include_details=False)
        load.assert_called_once_with(include_details=False)

    def test_delayed_detail_sweep_cannot_reopen_a_confirmed_final_result(self):
        now = timezone.now()
        _store_header(event(state='finished'), now)
        row, changed = _store_header(event(), now - timedelta(seconds=20))
        self.assertFalse(changed)
        self.assertEqual(row.payload['status']['type'], 'finished')

    def test_block_is_reported_and_does_not_erase_last_good_snapshot_or_retry_immediately(self):
        ApiCache.objects.create(cache_key="live", kind="live", payload=[event()], fetched_at=timezone.now())
        with patch("apps.sofascore.client.load_live_events", side_effect=PageBlocked("HTTP 403")) as load:
            refresh_live_if_due()
            refresh_live_if_due()
        self.assertEqual(load.call_count, 1)
        self.assertEqual(len(ApiCache.objects.get(cache_key="live").payload), 1)
        self.assertIn("403", ApiCache.objects.get(cache_key="live:attempt").payload["detail"])

    def test_departed_live_game_is_finalized_and_missing_resources_are_retried(self):
        ApiCache.objects.create(cache_key="live", kind="live", payload=[event()], fetched_at=timezone.now())
        finished = event(state="finished")
        with patch("apps.sofascore.client.load_live_events", return_value=[]), patch("apps.sofascore.client.load_event", return_value=finished), patch("apps.sofascore.live.project_cache"), patch("apps.sofascore.live_details.refresh_fixture_resources", return_value={"statistics": {"error": "pending"}}) as details:
            refresh_live_scores()
            details.assert_called_once_with(1, force=True)
        self.assertEqual(ApiCache.objects.get(cache_key="event:1").payload["status"]["type"], "finished")
        self.assertEqual(ApiCache.objects.get(cache_key="live:pending-finish").payload["ids"], [1])
        with patch("apps.sofascore.client.load_live_events", return_value=[]), patch("apps.sofascore.client.load_event", return_value=finished), patch("apps.sofascore.live.project_cache"), patch("apps.sofascore.live_details.refresh_fixture_resources", return_value={"statistics": {"available": True}}):
            refresh_live_scores()
        self.assertEqual(ApiCache.objects.get(cache_key="live:pending-finish").payload["ids"], [])

    def test_fast_feed_never_waits_for_catalog_projection_or_details(self):
        with patch('apps.sofascore.client.load_live_events', return_value=[event()]), patch('apps.sofascore.live.project_cache') as project, patch('apps.sofascore.live.refresh_live_details') as details:
            refresh_live_if_due(include_details=False)
        project.assert_not_called()
        details.assert_not_called()
        self.assertEqual(ApiCache.objects.get(cache_key='live').payload[0]['id'], 1)
        self.assertTrue(ApiCache.objects.get(cache_key='live:attempt').payload['ok'])

    def test_fast_feed_queues_final_whistle_for_independent_detail_worker(self):
        ApiCache.objects.create(cache_key='live', kind='live', payload=[event()], fetched_at=timezone.now())
        with patch('apps.sofascore.client.load_live_events', return_value=[]):
            refresh_live_scores(include_details=False)
        self.assertEqual(ApiCache.objects.get(cache_key='live:pending-finish').payload['ids'], [1])
        with patch('apps.sofascore.client.load_event', return_value=event(state='finished')), patch('apps.sofascore.live.project_cache'), patch('apps.sofascore.live_details.refresh_fixture_resources', return_value={'statistics': {'available': True}}):
            refresh_live_details()
        self.assertEqual(ApiCache.objects.get(cache_key='event:1').payload['status']['type'], 'finished')
        self.assertEqual(ApiCache.objects.get(cache_key='live:pending-finish').payload['ids'], [])

    def test_detail_completion_does_not_erase_newly_queued_finishes(self):
        _pending_update(add={1})
        _pending_update(add={2})
        _pending_update(remove={1})
        self.assertEqual(ApiCache.objects.get(cache_key='live:pending-finish').payload['ids'], [2])

    def test_cached_final_whistle_is_used_even_if_live_snapshot_was_not_cleaned(self):
        ApiCache.objects.create(cache_key='live', kind='live', payload=[event()], fetched_at=timezone.now())
        _store_header(event(state='finished'), timezone.now())
        response = LiveScoresView.as_view()(APIRequestFactory().get('/'))
        self.assertEqual(response.data['data'], [])
        with patch('apps.sofascore.client.load_event') as load, patch('apps.sofascore.live.project_cache') as project:
            refresh_live_statuses()
        load.assert_not_called()
        project.assert_called_once()
        self.assertEqual(ApiCache.objects.get(cache_key='live').payload, [])

    def test_failed_confirmation_does_not_starve_other_missing_matches(self):
        games = [{**event(i), '_live_missing': True} for i in (1, 2, 3)]
        ApiCache.objects.create(cache_key='live', kind='live', payload=games, fetched_at=timezone.now())
        with patch('apps.sofascore.client.load_event', side_effect=[PageBlocked('HTTP 403'), event(2, state='finished')]), patch('apps.sofascore.live.project_cache'):
            refresh_live_statuses(max_events=2)
        self.assertEqual([e['id'] for e in ApiCache.objects.get(cache_key='live').payload], [1, 3])
        with patch('apps.sofascore.client.load_event', return_value=event(3, state='finished')) as load, patch('apps.sofascore.live.project_cache'):
            refresh_live_statuses(max_events=1)
        load.assert_called_once_with(3)

    def test_stale_live_feed_cannot_reopen_a_final_even_with_newer_timestamp(self):
        _store_header(event(state='finished'), timezone.now())
        row, changed = _store_header(event(), timezone.now() + timedelta(minutes=2))
        self.assertFalse(changed)
        self.assertEqual(row.payload['status']['type'], 'finished')
        with patch('apps.sofascore.client.load_live_events', return_value=[event()]):
            refresh_live_scores(include_details=False)
        self.assertEqual(ApiCache.objects.get(cache_key='live').payload, [])

    @override_settings(SOFASCORE_OFFLINE=False)
    def test_online_web_also_schedules_confirmation_without_loading_heavy_details(self):
        with patch('apps.sofascore.live.refresh_live_if_due') as feed, patch('apps.sofascore.live.schedule_live_statuses') as schedule:
            LiveScoresView.as_view()(APIRequestFactory().get('/'))
        feed.assert_called_once_with(include_details=False)
        schedule.assert_called_once_with()

    def test_background_confirmation_is_nonblocking_and_shared_throttled(self):
        with patch('apps.sofascore.live.Thread') as thread, patch('apps.sofascore.live.refresh_live_statuses') as load:
            schedule_live_statuses()
            load.assert_not_called()
            thread.return_value.start.assert_called_once()
            thread.call_args.kwargs['target']()
            schedule_live_statuses()
            self.assertEqual(thread.call_count, 1)
        load.assert_called_once_with()


class LiveResourceTests(TestCase):
    def test_failed_projection_preserves_last_valid_resource(self):
        previous = ApiCache.objects.create(cache_key="event-stats:1", kind="event", payload=[{"old": True}], fetched_at=timezone.now() - timedelta(minutes=5))
        with patch("apps.sofascore.live_details.RESOURCES", (("statistics", "event-stats", lambda eid: [{"new": True}], 30),)), patch("apps.sofascore.live_details.project_cache", side_effect=ValueError("invalid")):
            coverage = refresh_fixture_resources(1)
        previous.refresh_from_db()
        self.assertEqual(previous.payload, [{"old": True}])
        self.assertTrue(coverage["statistics"]["available"])
        self.assertIn("invalid", coverage["statistics"]["error"])

    def test_recent_resource_is_reused_and_empty_event_list_is_valid(self):
        from unittest.mock import Mock
        loader = Mock(return_value=[])
        ApiCache.objects.create(cache_key="event-incidents:1", kind="event", payload=[{"old": True}], fetched_at=timezone.now())
        with patch("apps.sofascore.live_details.RESOURCES", (("incidents", "event-incidents", loader, 30),)), patch("apps.sofascore.live_details.project_cache"):
            refresh_fixture_resources(1)
            loader.assert_not_called()
            refresh_fixture_resources(1, force=True)
        self.assertEqual(ApiCache.objects.get(cache_key="event-incidents:1").payload, [])

    def test_freshness_uses_provider_snapshot_time(self):
        match = SimpleNamespace(sofascore_id=1, status="live")
        self.assertTrue(fixture_freshness(match)[1])
        row = ApiCache.objects.create(cache_key="event:1", kind="event", payload=event(), fetched_at=timezone.now())
        self.assertFalse(fixture_freshness(match)[1])
        row.fetched_at -= timedelta(minutes=2)
        row.save()
        self.assertTrue(fixture_freshness(match)[1])
