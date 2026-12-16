"""Billing permission classes.

Payment state is not something the person being billed gets to set.
"""

from rest_framework.permissions import BasePermission

BILLING_ROLES = ('admin', 'receptionist')


class CanSettleBill(BasePermission):
    """Only billing staff may change whether a bill is paid.

    A patient's own bills are inside their queryset, so without this the
    detail-route payment actions would happily accept their own request.
    """
    message = "Only reception or an administrator can change payment status."

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role in BILLING_ROLES
