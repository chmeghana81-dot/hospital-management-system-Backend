"""Doctors URL routes.

Mounted by hospital_core.urls under /api/.
"""

from django.urls import include, path
from rest_framework.routers import SimpleRouter

from .views import DoctorViewSet

app_name = "doctors"

router = SimpleRouter()
router.register('doctors', DoctorViewSet, basename='doctor')

urlpatterns = [
    path("", include(router.urls)),
]
