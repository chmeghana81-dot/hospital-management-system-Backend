"""Appointments permission classes.

Role alone is not enough here: a patient is allowed to act on appointments, but
only on their own. These classes answer the ownership half of that question --
the role half lives in authentication.permissions.
"""

from rest_framework.permissions import BasePermission

STAFF_ROLES = ('admin', 'receptionist')


class CanBookAppointment(BasePermission):
    """Who may create an appointment at all.

    Patients book for themselves (the view pins the patient to their own
    profile); reception and admins book on anyone's behalf. Doctors do not
    create appointments.
    """
    message = "Your role cannot create appointments."

    def has_permission(self, request, view):
        return (
            request.user.is_authenticated
            and request.user.role in STAFF_ROLES + ('patient',)
        )


class IsAppointmentParticipantOrStaff(BasePermission):
    """Object-level: only the appointment's own patient, its own doctor, or
    staff may read or modify it."""
    message = "This appointment does not belong to you."

    def has_object_permission(self, request, view, obj):
        role = request.user.role
        if role in STAFF_ROLES:
            return True
        if role == 'doctor':
            return obj.doctor.user_id == request.user.id
        if role == 'patient':
            return obj.patient.user_id == request.user.id
        return False


class IsSchedulingStaff(BasePermission):
    """Reception and admins only -- used for destructive scheduling actions."""
    message = "Only reception or an administrator can do this."

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role in STAFF_ROLES
