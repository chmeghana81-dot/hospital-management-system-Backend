"""Intelligence URL routes.

Mounted by hospital_core.urls under /api/, giving:

    /api/intelligence/overview/
    /api/intelligence/appointments/   ?days=30
    /api/intelligence/revenue/        ?days=30
    /api/intelligence/doctors/        ?days=30
    /api/intelligence/pharmacy/       ?threshold=10
"""

from django.urls import include, path
from rest_framework.routers import SimpleRouter

from .views import ReportViewSet

app_name = "intelligence"

router = SimpleRouter()
router.register('intelligence', ReportViewSet, basename='intelligence')

urlpatterns = [
    path("", include(router.urls)),
]
