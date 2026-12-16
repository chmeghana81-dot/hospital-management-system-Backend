"""Departments API views."""

from django.db.models import Count
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from authentication.permissions import IsAdmin
from doctors.serializers import DoctorSerializer

from .models import Department
from .serializers import DepartmentSerializer


class DepartmentViewSet(viewsets.ModelViewSet):
    queryset = Department.objects.all()
    serializer_class = DepartmentSerializer
    permission_classes = [IsAuthenticated]

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsAdmin()]
        return [IsAuthenticated()]

    def get_queryset(self):
        # order_by is explicit because Django ignores Meta.ordering on
        # aggregation queries -- without it annotate() silently makes
        # pagination non-deterministic again.
        qs = (Department.objects
              .annotate(doctor_count=Count('doctors'))
              .order_by('name'))
        name = self.request.query_params.get('name')
        if name:
            qs = qs.filter(name__icontains=name)
        return qs

    @action(detail=True, methods=['get'])
    def doctors(self, request, pk=None):
        department = self.get_object()
        doctors = department.doctors.select_related('user', 'department')
        is_available = request.query_params.get('is_available')
        if is_available is not None:
            doctors = doctors.filter(is_available=is_available.lower() == 'true')
        return Response(DoctorSerializer(doctors, many=True).data)
