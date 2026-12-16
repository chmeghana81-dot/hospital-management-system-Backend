"""Departments serializers."""

from rest_framework import serializers

from .models import Department


class DepartmentSerializer(serializers.ModelSerializer):
    doctor_count = serializers.SerializerMethodField()

    def get_doctor_count(self, obj) -> int:
        """Prefers the queryset annotation from DepartmentViewSet; the old
        `source='doctors.count'` fired one COUNT per row. Falls back to a
        query for instances that arrive un-annotated."""
        annotated = getattr(obj, 'doctor_count', None)
        return obj.doctors.count() if annotated is None else annotated

    class Meta:
        model = Department
        fields = ('id', 'name', 'description', 'doctor_count',
                  'created_at', 'updated_at')
        read_only_fields = ('id', 'created_at', 'updated_at')
