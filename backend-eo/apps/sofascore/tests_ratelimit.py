from django.test import SimpleTestCase, override_settings

from . import ratelimit


class RateLimitTests(SimpleTestCase):
    def setUp(self):
        ratelimit._fallback = False

    def tearDown(self):
        ratelimit._fallback = False

    @override_settings(SOFASCORE_REQUESTS_PER_SECOND=4)
    def test_configured_rate_sets_the_interval(self):
        self.assertEqual(ratelimit.rate(), 4)
        self.assertAlmostEqual(ratelimit.interval(), 0.25)

    @override_settings(SOFASCORE_REQUESTS_PER_SECOND=4)
    def test_first_block_drops_back_to_one_request_per_second_for_the_rest_of_the_process(self):
        ratelimit.register_block()
        self.assertEqual((ratelimit.rate(), ratelimit.interval()), (1.0, 1.0))

    @override_settings(SOFASCORE_REQUESTS_PER_SECOND=0)
    def test_invalid_rate_falls_back_to_the_safe_default(self):
        self.assertEqual(ratelimit.rate(), 1.0)
