"""Prescriptions permission classes.

A prescription is a clinical record: being *a* doctor is not authority to write
on *another* doctor's appointment.
"""

from rest_framework.permissions import BasePermission


class CanWritePrescription(BasePermission):
    """Only doctors and admins may create or modify prescriptions."""
    message = "Only a doctor or an administrator can write prescriptions."

    def has_permission(self, request, view):
        return (
            request.user.is_authenticated
            and request.user.role in ('admin', 'doctor')
        )


class IsPrescribingDoctorOrAdmin(BasePermission):
    """Object-level: a doctor may only touch prescriptions attached to their
    own appointments."""
    message = "This prescription belongs to another doctor's appointment."

    def has_object_permission(self, request, view, obj):
        if request.user.role == 'admin':
            return True
        if request.user.role == 'doctor':
            return obj.appointment.doctor.user_id == request.user.id
        return False
