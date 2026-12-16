"""Prescriptions URL routes.

Mounted by hospital_core.urls under /api/.
"""

from django.urls import include, path
from rest_framework.routers import SimpleRouter

from .views import MedicineViewSet, PrescriptionViewSet

app_name = "prescriptions"

router = SimpleRouter()
router.register('prescriptions', PrescriptionViewSet, basename='prescription')
router.register('medicines', MedicineViewSet, basename='medicine')

urlpatterns = [
    path("", include(router.urls)),
]
