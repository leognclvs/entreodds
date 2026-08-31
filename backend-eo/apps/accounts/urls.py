from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    ChangePasswordView,
    InviteLinkViewSet,
    MeView,
    ProfileViewSet,
    RegisterView,
    SiteConfigView,
    SiteFlagViewSet,
    ValidateInviteCodeView,
)

router = DefaultRouter()
router.register("profiles", ProfileViewSet, basename="profile")
router.register("invite-links", InviteLinkViewSet, basename="invite-link")
router.register("site-flags", SiteFlagViewSet, basename="site-flag")

urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("me/", MeView.as_view(), name="me"),
    path("change-password/", ChangePasswordView.as_view(), name="change-password"),
    path("invite-links/validate/", ValidateInviteCodeView.as_view(), name="invite-validate"),
    path("site-config/", SiteConfigView.as_view(), name="site-config"),
    *router.urls,
]
