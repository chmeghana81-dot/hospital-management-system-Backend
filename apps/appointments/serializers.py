"""Appointments serializers."""

from django.utils import timezone
from rest_framework import serializers

from doctors.models import Doctor
from doctors.serializers import DoctorSerializer
from patients.models import Patient
from patients.serializers import PatientSerializer

from .models import ACTIVE_STATUSES, SLOT_DURATION, Appointment


class AppointmentSerializer(serializers.ModelSerializer):
    patient_details = PatientSerializer(source='patient', read_only=True)
    doctor_details = DoctorSerializer(source='doctor', read_only=True)
    patient_id = serializers.PrimaryKeyRelatedField(
        source='patient',
        queryset=Patient.objects.all(),
        write_only=True
    )
    doctor_id = serializers.PrimaryKeyRelatedField(
        source='doctor',
        queryset=Doctor.objects.all(),
        write_only=True
    )

    class Meta:
        model = Appointment
        fields = ('id', 'patient', 'patient_id', 'patient_details',
                  'doctor', 'doctor_id', 'doctor_details',
                  'appointment_date', 'status', 'reason', 'notes',
                  'created_at', 'updated_at')
        read_only_fields = ('id', 'patient', 'doctor', 'status',
                            'created_at', 'updated_at')

    def validate_appointment_date(self, value):
        if value < timezone.now():
            raise serializers.ValidationError(
                "Appointments cannot be booked in the past."
            )
        return value

    def validate(self, attrs):
        doctor = attrs.get('doctor') or getattr(self.instance, 'doctor', None)
        appointment_date = (
            attrs.get('appointment_date')
            or getattr(self.instance, 'appointment_date', None)
        )

        if doctor and not doctor.is_available:
            raise serializers.ValidationError(
                {"doctor_id": "This doctor is not currently accepting appointments."}
            )

        if doctor and appointment_date:
            # An appointment occupies a slot, not an instant -- compare against
            # the whole window so near-miss bookings are caught too.
            window_start = appointment_date - SLOT_DURATION
            window_end = appointment_date + SLOT_DURATION
            clashing = Appointment.objects.filter(
                doctor=doctor,
                appointment_date__gt=window_start,
                appointment_date__lt=window_end,
                status__in=ACTIVE_STATUSES,
            )
            if self.instance:
                clashing = clashing.exclude(id=self.instance.id)
            if clashing.exists():
                raise serializers.ValidationError(
                    "Doctor already has an appointment within "
                    f"{int(SLOT_DURATION.total_seconds() // 60)} minutes of this time."
                )

        return attrs


class AppointmentStatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Appointment.STATUS_CHOICES)
    notes = serializers.CharField(required=False, allow_blank=True)

    def validate_status(self, value):
        if value == 'approved':
            # Check if doctor is available
            appointment = self.context.get('appointment')
            if appointment and appointment.doctor:
                if not appointment.doctor.is_available:
                    raise serializers.ValidationError("Doctor is not available")
        return value
