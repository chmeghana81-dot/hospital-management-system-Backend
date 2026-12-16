"""Patients URL routes.

Mounted by hospital_core.urls under /api/.
"""

from django.urls import include, path
from rest_framework.routers import SimpleRouter

from .views import PatientViewSet

app_name = "patients"

router = SimpleRouter()
router.register('patients', PatientViewSet, basename='patient')

urlpatterns = [
    path("", include(router.urls)),
]
