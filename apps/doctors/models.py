from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from departments.models import Department


class Doctor(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='doctor_profile'
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        null=True,
        related_name='doctors'
    )
    specialization = models.CharField(max_length=100)
    phone = models.CharField(max_length=15)
    experience = models.PositiveIntegerField(
        default=0, validators=[MinValueValidator(0)]
    )
    is_available = models.BooleanField(default=True)
    consultation_fee = models.DecimalField(
        max_digits=10, decimal_places=2, default=0,
        validators=[MinValueValidator(0)]
    )
    available_days = models.JSONField(default=list)  # ['Monday', 'Wednesday']
    available_time_start = models.TimeField(null=True, blank=True)
    available_time_end = models.TimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['user__first_name', 'user__last_name', 'id']
        indexes = [
            models.Index(fields=['is_available']),
            models.Index(fields=['specialization']),
        ]

    def __str__(self):
        return f"Dr. {self.user.get_full_name()}"
