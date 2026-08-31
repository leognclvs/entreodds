from rest_framework.routers import DefaultRouter

from .views import ArticleViewSet, AuthorViewSet, SavedPostViewSet

router = DefaultRouter()
router.register("authors", AuthorViewSet, basename="author")
router.register("articles", ArticleViewSet, basename="article")
router.register("saved-posts", SavedPostViewSet, basename="saved-post")

urlpatterns = router.urls
