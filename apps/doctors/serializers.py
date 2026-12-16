"""Doctors serializers."""

from rest_framework import serializers

from authentication.models import User
from authentication.serializers import UserSerializer

from .models import Doctor


class DoctorSerializer(serializers.ModelSerializer):
    user_details = UserSerializer(source='user', read_only=True)
    user_id = serializers.PrimaryKeyRelatedField(
        source='user',
        queryset=User.objects.filter(role='doctor'),
        write_only=True
    )
    department_name = serializers.CharField(source='department.name', read_only=True)
    full_name = serializers.CharField(source='user.get_full_name', read_only=True)

    class Meta:
        model = Doctor
        fields = ('id', 'user', 'user_id', 'user_details', 'full_name',
                  'department', 'department_name', 'specialization',
                  'phone', 'experience', 'is_available', 'consultation_fee',
                  'available_days', 'available_time_start', 'available_time_end',
                  'created_at', 'updated_at')
        read_only_fields = ('id', 'user', 'created_at', 'updated_at')

    def get_fields(self):
        """`user_id` is accepted only when creating a profile.

        It writes to `user` via source=, so listing `user` in read_only_fields
        does not protect it -- without this, anyone who can PATCH a doctor
        profile could hand it to a different account.
        """
        fields = super().get_fields()
        if self.instance is not None:
            fields.pop('user_id', None)
        return fields

    def validate_available_days(self, value):
        if not isinstance(value, list):
            raise serializers.ValidationError("available_days must be a list of day names.")
        valid = {'Monday', 'Tuesday', 'Wednesday', 'Thursday',
                 'Friday', 'Saturday', 'Sunday'}
        unknown = [d for d in value if d not in valid]
        if unknown:
            raise serializers.ValidationError(
                f"Unknown day(s): {', '.join(map(str, unknown))}. "
                f"Use full day names, e.g. ['Monday', 'Wednesday']."
            )
        return value

    def validate(self, attrs):
        start = attrs.get('available_time_start',
                          getattr(self.instance, 'available_time_start', None))
        end = attrs.get('available_time_end',
                        getattr(self.instance, 'available_time_end', None))
        if start and end and start >= end:
            raise serializers.ValidationError(
                {"available_time_end": "End of availability must be after the start."}
            )
        return attrs
