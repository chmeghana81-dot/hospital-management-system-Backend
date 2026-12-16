"""Billing URL routes.

Mounted by hospital_core.urls under /api/.
"""

from django.urls import include, path
from rest_framework.routers import SimpleRouter

from .views import BillViewSet

app_name = "billing"

router = SimpleRouter()
router.register('bills', BillViewSet, basename='bill')

urlpatterns = [
    path("", include(router.urls)),
]
