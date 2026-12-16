"""Intelligence permission classes.

Reporting aggregates across every patient and every bill in the hospital, so it
is staff-only. Doctors and patients are deliberately excluded: a doctor's view
of their own workload belongs on the doctors domain, scoped to them.
"""

from rest_framework.permissions import BasePermission

REPORTING_ROLES = ('admin', 'receptionist')


class CanViewReports(BasePermission):
    message = "Reporting is available to reception and administrators only."

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role in REPORTING_ROLES
