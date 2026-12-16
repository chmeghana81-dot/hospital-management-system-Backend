"""Appointments URL routes.

Mounted by hospital_core.urls under /api/.
"""

from django.urls import include, path
from rest_framework.routers import SimpleRouter

from .views import AppointmentViewSet

app_name = "appointments"

router = SimpleRouter()
router.register('appointments', AppointmentViewSet, basename='appointment')

urlpatterns = [
    path("", include(router.urls)),
]
