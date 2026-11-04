from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views
from .community_views import RoundViewSet, EntryViewSet

router = DefaultRouter()
router.register('studies', views.StudyViewSet, basename='sports-study')
router.register('watches', views.WatchViewSet, basename='sports-watch')
router.register('notices', views.NoticeViewSet, basename='sports-notice')
router.register('rounds', RoundViewSet, basename='community-round')
router.register('entries', EntryViewSet, basename='community-entry')
urlpatterns = [path('capabilities/', views.capabilities), path('options/', views.options),
               path('analysis/', views.analysis), path('scenario/', views.simulate), path('report/', views.report),
               path('', include(router.urls))]
