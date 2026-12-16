"""Departments URL routes.

Mounted by hospital_core.urls under /api/.
"""

from django.urls import include, path
from rest_framework.routers import SimpleRouter

from .views import DepartmentViewSet

app_name = "departments"

router = SimpleRouter()
router.register('departments', DepartmentViewSet, basename='department')

urlpatterns = [
    path("", include(router.urls)),
]
