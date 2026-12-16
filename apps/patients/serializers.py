"""Patients serializers."""

from rest_framework import serializers

from authentication.models import User
from authentication.serializers import UserSerializer

from .models import Patient


class PatientSerializer(serializers.ModelSerializer):
    user_details = UserSerializer(source='user', read_only=True)
    user_id = serializers.PrimaryKeyRelatedField(
        source='user',
        queryset=User.objects.filter(role='patient'),
        write_only=True
    )
    full_name = serializers.CharField(source='user.get_full_name', read_only=True)

    class Meta:
        model = Patient
        fields = ('id', 'user', 'user_id', 'user_details', 'full_name',
                  'age', 'gender', 'blood_group', 'address', 'phone',
                  'medical_history', 'allergies', 'created_at', 'updated_at')
        read_only_fields = ('id', 'user', 'created_at', 'updated_at')

    def get_fields(self):
        """`user_id` is accepted only when creating a profile.

        It writes to `user` via source=, so listing `user` in read_only_fields
        does not protect it -- without this, anyone who can PATCH a patient
        profile could hand it to a different account.
        """
        fields = super().get_fields()
        if self.instance is not None:
            fields.pop('user_id', None)
        return fields
