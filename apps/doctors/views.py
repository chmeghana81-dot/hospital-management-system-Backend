"""Doctors API views."""

from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from authentication.permissions import IsAdmin

from .models import Doctor
from .serializers import DoctorSerializer


class DoctorViewSet(viewsets.ModelViewSet):
    queryset = Doctor.objects.all()
    serializer_class = DoctorSerializer
    permission_classes = [IsAuthenticated]

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsAdmin()]
        return [IsAuthenticated()]

    def get_queryset(self):
        qs = Doctor.objects.select_related('user', 'department')

        department_id = self.request.query_params.get('department_id')
        specialization = self.request.query_params.get('specialization')
        is_available = self.request.query_params.get('is_available')
        available_day = self.request.query_params.get('available_day')
        max_fee = self.request.query_params.get('max_fee')

        if department_id:
            qs = qs.filter(department_id=department_id)
        if specialization:
            qs = qs.filter(specialization__icontains=specialization)
        if is_available is not None:
            qs = qs.filter(is_available=is_available.lower() == 'true')
        if available_day:
            # available_days is a JSON list. A `__contains` lookup would be
            # PostgreSQL-only, so match in Python to keep every backend
            # (including test databases) working. The doctor table is small.
            matching = [
                d.pk for d in qs.only('pk', 'available_days')
                if available_day in (d.available_days or [])
            ]
            qs = qs.filter(pk__in=matching)
        if max_fee:
            qs = qs.filter(consultation_fee__lte=max_fee)

        return qs

    @action(detail=False, methods=['get'])
    def available(self, request):
        doctors = self.get_queryset().filter(is_available=True)
        return Response(self.get_serializer(doctors, many=True).data)

    @action(detail=False, methods=['get', 'patch'])
    def my_profile(self, request):
        try:
            doctor = request.user.doctor_profile
        except Doctor.DoesNotExist:
            return Response(
                {"error": "Doctor profile not found"},
                status=status.HTTP_404_NOT_FOUND
            )
        if request.method == 'GET':
            return Response(self.get_serializer(doctor).data)
        serializer = self.get_serializer(doctor, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['patch'])
    def toggle_availability(self, request, pk=None):
        doctor = self.get_object()
        user = request.user
        if user.role != 'admin' and getattr(user, 'doctor_profile', None) != doctor:
            return Response(
                {"error": "You can only toggle your own availability"},
                status=status.HTTP_403_FORBIDDEN
            )
        doctor.is_available = not doctor.is_available
        doctor.save()
        return Response(self.get_serializer(doctor).data)
