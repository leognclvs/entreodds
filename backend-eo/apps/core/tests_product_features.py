from types import SimpleNamespace
from unittest.mock import patch
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings, RequestFactory
from django.utils import timezone
from apps.billing.models import Plan, PlanFeature, StoreProduct, UserTackle, TackleTransaction
from apps.billing.serializers import PlanSerializer
from apps.billing.services import admin_adjust_tackle, purchase_product, grant_store_product_access, has_feature
from apps.billing.signals import distribuir_premios_do_bolao, distribuir_recompensas_da_liga
from apps.billing.stripe_service import criar_checkout_loja
from apps.boloes.models import Bolao
from apps.calculators.models import PublicPrediction
from apps.calculators.services import place_public_prediction
from apps.content.models import Article
from apps.social.models import Comment
from .promotion_policy import validate_no_betting_promotion, promotion_db_pattern


@override_settings(LEGACY_GAME_FEATURES_ENABLED=False)
class DormantProductTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_superuser(email='features@example.com', password='test')
        self.wallet = UserTackle.objects.create(user=self.user, balance=125)
        self.cash = StoreProduct.objects.create(name='Relatório de futebol', real_price='20.00', tackle_price=30)
        self.pool = StoreProduct.objects.create(name='Acesso', real_price='20.00', access_grant_type='bolao')
        self.tokens = StoreProduct.objects.create(name='Só Tackle', tackle_price=10)

    def test_dormant_apis_are_blocked_for_anonymous_and_staff(self):
        paths = ['/api/odds/bookmakers/', '/api/calculators/public-predictions/', '/api/calculators/backtest/',
                 '/api/boloes/boloes/', '/api/billing/my-wallet/', '/api/billing/store/purchase/',
                 '/api/billing/admin/adjust-tackle/', '/api/social/ranking/reward/', '/api/liga/recompensas/',
                 '/api/liga/recompensas.json', '/api/billing/my-tackle-transactions.json',
                 '/admin/boloes/bolao/', '/admin/odds/bookmaker/', '/admin/billing/usertackle/']
        for authenticated in (False, True):
            if authenticated:
                self.client.force_login(self.user)
            for path in paths:
                for method in ('get', 'post'):
                    with self.subTest(path=path, authenticated=authenticated, method=method):
                        self.assertEqual(getattr(self.client, method)(path).status_code, 404)
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.balance, 125)
        self.assertEqual(TackleTransaction.objects.count(), 0)

    def test_direct_service_calls_cannot_create_predictions_or_move_wallet(self):
        with self.assertRaises(ValidationError):
            place_public_prediction(user=self.user)
        with self.assertRaises(ValidationError):
            admin_adjust_tackle(user=self.user, amount=500, type='admin_grant')
        with self.assertRaises(ValidationError):
            purchase_product(user=self.user, product=self.cash)
        self.assertEqual(PublicPrediction.objects.count(), 0)
        self.assertEqual(TackleTransaction.objects.count(), 0)

    def test_reward_receivers_are_noops_without_removing_old_balance(self):
        distribuir_premios_do_bolao(None, SimpleNamespace(id=1, name='Pool', prize_config=[{'position': 1, 'tackle': 500}]), [SimpleNamespace(user=self.user)])
        distribuir_recompensas_da_liga(None, SimpleNamespace(id=1), [{'user': self.user, 'tackle_amount': 500}])
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.balance, 125)
        self.assertEqual(TackleTransaction.objects.count(), 0)

    def test_cash_store_stays_available_but_pool_and_token_only_products_are_hidden(self):
        data = self.client.get('/api/billing/products/').json()['results']
        ids = {row['id'] for row in data}
        self.assertIn(str(self.cash.pk), ids)
        self.assertNotIn(str(self.pool.pk), ids)
        self.assertNotIn(str(self.tokens.pk), ids)
        self.assertIsNone(next(row for row in data if row['id'] == str(self.cash.pk))['tackle_price'])
        self.cash.refresh_from_db()
        self.assertEqual(self.cash.tackle_price, 30)
        self.assertEqual(StoreProduct.objects.filter(pk__in=[self.cash.pk, self.pool.pk, self.tokens.pk]).count(), 3)

    def test_paid_pool_checkout_and_grants_are_blocked_before_stripe(self):
        with patch('apps.billing.stripe_service._stripe_configurado') as configure:
            with self.assertRaises(ValidationError):
                criar_checkout_loja(user=self.user, product=self.pool, success_url='https://example.com', cancel_url='https://example.com')
        configure.assert_not_called()
        with self.assertRaises(ValidationError):
            grant_store_product_access(user=self.user, product=self.pool)

    def test_editing_an_active_product_preserves_its_dormant_token_configuration(self):
        self.client.force_login(self.user)
        response = self.client.patch(f'/api/billing/products/{self.cash.pk}/', data={'name': 'Relatório atualizado', 'tackle_price': None}, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        self.cash.refresh_from_db()
        self.assertEqual(self.cash.name, 'Relatório atualizado')
        self.assertEqual(self.cash.tackle_price, 30)

    def test_legacy_plan_benefits_are_hidden_without_deleting_them(self):
        plan, _ = Plan.objects.get_or_create(slug='audit', defaults={'name': 'Audit'})
        for key in ('advanced_statistics', 'create_bolao', 'bet_journal', 'strategy_simulator', 'exclusive_pools'):
            PlanFeature.objects.create(plan=plan, feature_key=key, enabled=True)
        data = PlanSerializer(plan).data
        self.assertEqual([row['feature_key'] for row in data['features']], ['advanced_statistics'])
        self.assertEqual(plan.features.count(), 5)
        self.assertEqual(has_feature(self.user, 'create_bolao'), (False, None))

    def test_django_admin_hides_legacy_models(self):
        request = RequestFactory().get('/admin/')
        request.user = self.user
        self.assertFalse(admin.site._registry[Bolao].has_module_permission(request))
        self.assertFalse(admin.site._registry[UserTackle].has_change_permission(request, self.wallet))

    def test_sports_and_regular_billing_routes_remain_available(self):
        for path in ('/api/catalog/competitions/', '/api/sofascore/leagues/', '/api/billing/plans/'):
            self.assertEqual(self.client.get(path).status_code, 200)

    @override_settings(LEGACY_GAME_FEATURES_ENABLED=True)
    def test_explicit_switch_restores_services_and_preserved_products(self):
        admin_adjust_tackle(user=self.user, amount=5, type='admin_grant')
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.balance, 130)
        self.assertEqual(self.client.get('/api/odds/bookmakers/').status_code, 200)
        data = self.client.get('/api/billing/products/').json()['results']
        self.assertIn(str(self.pool.pk), {row['id'] for row in data})

    def test_known_promotions_are_blocked_but_neutral_football_discussion_is_allowed(self):
        for value in ('https://example.bet.br/cupom', 'https://betano.com', 'Aposte aqui para ganhar'):
            with self.assertRaises(ValidationError):
                validate_no_betting_promotion(value)
        validate_no_betting_promotion('Notícia sobre a proibição de apostas e a classificação do campeonato.')
        validate_no_betting_promotion('https://www.gov.br/fazenda')

    def test_old_promotional_comments_are_hidden_not_deleted(self):
        article = Article.objects.create(slug='audit', title='Jogo', content='Futebol', published_at=timezone.now(), status='publicado')
        old = Comment.objects.create(user=self.user, article=article, body='https://example.bet.br/oferta')
        normal = Comment.objects.create(user=self.user, article=article, body='Bom jogo!')
        data = self.client.get('/api/social/comments/').json()['results']
        self.assertNotIn(str(old.pk), {row['id'] for row in data})
        self.assertIn(str(normal.pk), {row['id'] for row in data})
        self.assertTrue(Comment.objects.filter(pk=old.pk).exists())

    def test_postgres_regex_uses_postgres_word_boundaries(self):
        with patch('django.db.connection.vendor', 'postgresql'):
            self.assertIn(r'\y', promotion_db_pattern())
            self.assertNotIn(r'\b', promotion_db_pattern())
