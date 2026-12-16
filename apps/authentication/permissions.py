"""Role-based permission classes.

These live in the authentication domain because they answer "who is this user?",
which is this app's concern. Other domains import from here rather than
redefining role checks.

Note: these are `has_permission` (request-level) checks only. They say nothing
about whether the user owns the object being acted on -- each domain is
responsible for its own object-level rules in its own permissions.py.
"""

from rest_framework.permissions import BasePermission


class IsAdmin(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == 'admin'


class IsDoctor(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == 'doctor'


class IsPatient(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == 'patient'


class IsReceptionist(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == 'receptionist'


class IsAdminOrDoctor(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role in ['admin', 'doctor']


class IsAdminOrReceptionist(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role in ['admin', 'receptionist']


class IsAdminOrPatient(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role in ['admin', 'patient']


class IsAdminOrDoctorOrReceptionist(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role in ['admin', 'doctor', 'receptionist']


class IsOwnerOrAdmin(BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.user.role == 'admin':
            return True

        # For Patient objects
        if hasattr(obj, 'user') and hasattr(obj, 'patient'):
            patient_obj = obj if hasattr(obj, 'patient') else obj.patient
            return patient_obj.user == request.user

        return False
