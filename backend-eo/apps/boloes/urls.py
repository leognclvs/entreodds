from rest_framework.routers import DefaultRouter

from .views import BolaoMatchViewSet, BolaoParticipantViewSet, BolaoPredictionViewSet, BolaoViewSet

router = DefaultRouter()
router.register("boloes", BolaoViewSet, basename="bolao")
router.register("matches", BolaoMatchViewSet, basename="bolao-match")
router.register("participants", BolaoParticipantViewSet, basename="bolao-participant")
router.register("predictions", BolaoPredictionViewSet, basename="bolao-prediction")

urlpatterns = router.urls
