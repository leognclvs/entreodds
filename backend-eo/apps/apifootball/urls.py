from rest_framework.routers import DefaultRouter

from .views import TrackedLeagueViewSet

router = DefaultRouter()
router.register("leagues", TrackedLeagueViewSet, basename="apifootball-league")

urlpatterns = router.urls
