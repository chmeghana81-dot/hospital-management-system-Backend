from datetime import timedelta

from django.db import models

from doctors.models import Doctor
from patients.models import Patient

# Appointments have no explicit duration, so a slot length defines what
# "already booked" means. Two bookings for one doctor inside this window
# collide.
SLOT_DURATION = timedelta(minutes=30)

# Statuses that still occupy the doctor's calendar.
ACTIVE_STATUSES = ('pending', 'approved')


class Appointment(models.Model):
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    )

    patient = models.ForeignKey(
        Patient,
        on_delete=models.CASCADE,
        related_name='appointments'
    )
    doctor = models.ForeignKey(
        Doctor,
        on_delete=models.CASCADE,
        related_name='appointments'
    )
    appointment_date = models.DateTimeField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    reason = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-appointment_date', '-id']
        indexes = [
            models.Index(fields=['appointment_date']),
            models.Index(fields=['status']),
            models.Index(fields=['doctor', 'appointment_date']),
        ]
        constraints = [
            # Backstop for the overlap check in the serializer: two requests
            # racing past validation still cannot both land on one slot.
            # Cancelled and completed appointments free the slot again.
            models.UniqueConstraint(
                fields=['doctor', 'appointment_date'],
                condition=models.Q(status__in=ACTIVE_STATUSES),
                name='unique_active_appointment_per_doctor_slot',
            ),
        ]

    def __str__(self):
        return f"Appointment {self.id} - {self.patient} with Dr. {self.doctor}"

    @property
    def slot_end(self):
        return self.appointment_date + SLOT_DURATION
