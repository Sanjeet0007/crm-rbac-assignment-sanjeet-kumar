from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import LeadViewSet, LoginView, LogoutView, MeView, PermissionTemplateViewSet, TeamViewSet

router = DefaultRouter()
router.register("leads", LeadViewSet, basename="lead")
router.register("templates", PermissionTemplateViewSet, basename="template")
router.register("team", TeamViewSet, basename="team")

urlpatterns = [
    path("auth/login/", LoginView.as_view()),
    path("auth/logout/", LogoutView.as_view()),
    path("auth/me/", MeView.as_view()),
    path("", include(router.urls)),
]
