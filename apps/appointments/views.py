"""Appointments API views."""

from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from patients.models import Patient

from .models import Appointment
from .permissions import (
    CanBookAppointment, IsAppointmentParticipantOrStaff, IsSchedulingStaff,
)
from .serializers import AppointmentSerializer, AppointmentStatusUpdateSerializer

STAFF_ROLES = ('admin', 'receptionist')


class AppointmentViewSet(viewsets.ModelViewSet):
    queryset = Appointment.objects.all()
    serializer_class = AppointmentSerializer
    permission_classes = [IsAuthenticated]

    def get_permissions(self):
        if self.action == 'create':
            return [CanBookAppointment()]
        if self.action == 'destroy':
            return [IsSchedulingStaff()]
        if self.action in ('retrieve', 'update', 'partial_update',
                           'cancel', 'update_status'):
            return [IsAuthenticated(), IsAppointmentParticipantOrStaff()]
        return [IsAuthenticated()]

    def perform_create(self, serializer):
        """Patients may only book for themselves. Without this, `patient_id` is
        an arbitrary primary key and any patient can book in another's name."""
        user = self.request.user
        if user.role == 'patient':
            try:
                profile = user.patient_profile
            except Patient.DoesNotExist:
                raise PermissionDenied(
                    "Your account has no patient profile, so it cannot book appointments."
                )
            serializer.save(patient=profile)
        else:
            serializer.save()

    def perform_update(self, serializer):
        """Only staff may move an appointment to a different patient or doctor."""
        user = self.request.user
        if user.role not in STAFF_ROLES:
            serializer.save(
                patient=serializer.instance.patient,
                doctor=serializer.instance.doctor,
            )
        else:
            serializer.save()

    def get_queryset(self):
        user = self.request.user
        # The serializer nests full patient and doctor objects, each of which
        # walks to user (and department) -- without this a page of 20 rows
        # costs about a hundred queries.
        base = Appointment.objects.select_related(
            'patient__user', 'doctor__user', 'doctor__department')

        if user.role in ['admin', 'receptionist']:
            qs = base
        elif user.role == 'doctor':
            qs = base.filter(doctor__user=user)
        elif user.role == 'patient':
            qs = base.filter(patient__user=user)
        else:
            return Appointment.objects.none()

        # Support filtering via query params on the list endpoint
        doctor_id = self.request.query_params.get('doctor_id')
        patient_id = self.request.query_params.get('patient_id')
        date = self.request.query_params.get('date')
        status_filter = self.request.query_params.get('status')

        if doctor_id:
            qs = qs.filter(doctor_id=doctor_id)
        if patient_id:
            qs = qs.filter(patient_id=patient_id)
        if date:
            qs = qs.filter(appointment_date__date=date)
        if status_filter:
            qs = qs.filter(status=status_filter)

        return qs

    @action(detail=True, methods=['post'])
    def update_status(self, request, pk=None):
        appointment = self.get_object()
        user = request.user

        if user.role not in ['admin', 'doctor', 'receptionist']:
            return Response(
                {"error": "You don't have permission to update appointment status"},
                status=status.HTTP_403_FORBIDDEN
            )
        if user.role == 'doctor' and appointment.doctor.user != user:
            return Response(
                {"error": "You can only update your own appointments"},
                status=status.HTTP_403_FORBIDDEN
            )

        serializer = AppointmentStatusUpdateSerializer(
            data=request.data,
            context={'appointment': appointment}
        )
        if serializer.is_valid():
            appointment.status = serializer.validated_data['status']
            if 'notes' in serializer.validated_data:
                appointment.notes = serializer.validated_data['notes']
            appointment.save()
            return Response(AppointmentSerializer(appointment).data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        appointment = self.get_object()
        user = request.user

        if user.role == 'doctor' and appointment.doctor.user != user:
            return Response(
                {"error": "You can only cancel your own appointments"},
                status=status.HTTP_403_FORBIDDEN
            )
        if user.role == 'patient' and appointment.patient.user != user:
            return Response(
                {"error": "You can only cancel your own appointments"},
                status=status.HTTP_403_FORBIDDEN
            )
        if appointment.status in ['cancelled', 'completed']:
            return Response(
                {"error": f"Cannot cancel an appointment with status '{appointment.status}'"},
                status=status.HTTP_400_BAD_REQUEST
            )

        appointment.status = 'cancelled'
        appointment.save()
        return Response(AppointmentSerializer(appointment).data)
