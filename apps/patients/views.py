"""Patients API views."""

from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from authentication.permissions import IsAdminOrReceptionist

from .models import Patient
from .serializers import PatientSerializer


class PatientViewSet(viewsets.ModelViewSet):
    queryset = Patient.objects.all()
    serializer_class = PatientSerializer
    permission_classes = [IsAuthenticated]

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsAdminOrReceptionist()]
        return [IsAuthenticated()]

    def get_queryset(self):
        user = self.request.user
        base = Patient.objects.select_related('user')

        if user.role in ['admin', 'receptionist', 'doctor']:
            qs = base
        elif user.role == 'patient':
            qs = base.filter(user=user)
        else:
            return Patient.objects.none()

        gender = self.request.query_params.get('gender')
        blood_group = self.request.query_params.get('blood_group')

        if gender:
            qs = qs.filter(gender=gender)
        if blood_group:
            qs = qs.filter(blood_group=blood_group)

        return qs

    @action(detail=False, methods=['get', 'patch'])
    def my_profile(self, request):
        try:
            patient = request.user.patient_profile
        except Patient.DoesNotExist:
            return Response(
                {"error": "Patient profile not found"},
                status=status.HTTP_404_NOT_FOUND
            )
        if request.method == 'GET':
            return Response(self.get_serializer(patient).data)
        serializer = self.get_serializer(patient, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
