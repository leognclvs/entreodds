from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APITestCase

from .models import FeedPost

User = get_user_model()


class FeedTests(APITestCase):
    def setUp(self):
        self.staff = User.objects.create_user(email="dono@x.com", password="x", is_staff=True)
        self.user = User.objects.create_user(email="amigo@x.com", password="x")

    def _poll(self, **extra):
        self.client.force_authenticate(self.staff)
        corpo = {"kind": "poll", "title": "Melhor time?", "poll_options": ["A", "B"], **extra}
        return self.client.post("/api/social/feed/", corpo, format="json")

    def test_staff_cria_postagem_e_leitura_e_publica(self):
        self.client.force_authenticate(self.staff)
        r = self.client.post("/api/social/feed/", {"kind": "post", "title": "Aviso", "body": "Texto"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.client.force_authenticate(None)
        r = self.client.get("/api/social/feed/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.data["results"]), 1)

    def test_usuario_comum_nao_publica(self):
        self.client.force_authenticate(self.user)
        r = self.client.post("/api/social/feed/", {"kind": "post", "body": "oi"}, format="json")
        self.assertEqual(r.status_code, 403)

    def test_enquete_exige_duas_opcoes_e_pergunta(self):
        self.assertEqual(self._poll(poll_options=["so uma"]).status_code, 400)
        self.assertEqual(self._poll(poll_options=["A", "a"]).status_code, 400)
        self.assertEqual(self._poll(title="").status_code, 400)

    def test_voto_unico_e_troca_de_voto(self):
        post = self._poll().data
        a, b = post["options"][0]["id"], post["options"][1]["id"]
        self.client.force_authenticate(self.user)
        r = self.client.post(f"/api/social/feed/{post['id']}/vote/", {"option": a}, format="json")
        self.assertEqual((r.status_code, r.data["total_votes"], r.data["my_vote"]), (200, 1, a))
        r = self.client.post(f"/api/social/feed/{post['id']}/vote/", {"option": b}, format="json")
        self.assertEqual((r.data["total_votes"], r.data["my_vote"]), (1, b))

    def test_voto_exige_login_e_opcao_valida_e_enquete_aberta(self):
        post = self._poll(closes_at=(timezone.now() + timedelta(days=1)).isoformat()).data
        self.client.force_authenticate(None)
        self.assertEqual(self.client.post(f"/api/social/feed/{post['id']}/vote/", {"option": post["options"][0]["id"]}, format="json").status_code, 401)
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.post(f"/api/social/feed/{post['id']}/vote/", {"option": "lixo"}, format="json").status_code, 400)
        FeedPost.objects.filter(pk=post["id"]).update(closes_at=timezone.now() - timedelta(minutes=1))
        r = self.client.post(f"/api/social/feed/{post['id']}/vote/", {"option": post["options"][0]["id"]}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_apagar_e_soft_delete(self):
        post = self._poll().data
        self.assertEqual(self.client.delete(f"/api/social/feed/{post['id']}/").status_code, 204)
        self.assertTrue(FeedPost.objects.filter(pk=post["id"], deleted_at__isnull=False).exists())
        self.assertEqual(self.client.get("/api/social/feed/").data["count"], 0)
