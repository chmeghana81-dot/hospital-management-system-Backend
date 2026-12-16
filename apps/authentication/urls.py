"""Authentication URL routes.

Mounted by hospital_core.urls under /api/. SimpleRouter (not DefaultRouter) so
that the eight domain routers mounted at the same prefix don't each try to own
the browsable API root at /api/ -- see /api/docs/ for the full index.
"""

from django.urls import include, path
from rest_framework.routers import SimpleRouter

from .views import AuthViewSet, UserViewSet

app_name = "authentication"

router = SimpleRouter()
router.register('auth', AuthViewSet, basename='auth')
router.register('users', UserViewSet, basename='user')

urlpatterns = [
    path("", include(router.urls)),
]
