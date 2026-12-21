"""Authentication serializers."""

from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_decode

from rest_framework import serializers

from .backends import users_with_phone
from .models import User


def unique_phone(value, instance=None):
    """Validate phone number uniqueness."""

    value = (value or '').strip()

    if not value:
        return value

    clashes = users_with_phone(value)

    if instance is not None:
        clashes = clashes.exclude(pk=instance.pk)

    if clashes.exists():
        raise serializers.ValidationError(
            'This phone number is already registered to another account.'
        )

    return value


class UserSerializer(serializers.ModelSerializer):
    """Read-only role serializer for normal users."""

    full_name = serializers.SerializerMethodField()

    class Meta:
        model = User

        fields = (
            'id',
            'username',
            'email',
            'first_name',
            'last_name',
            'full_name',
            'role',
            'phone',
            'address',
            'profile_picture',
            'is_active',
            'date_joined',
        )

        read_only_fields = (
            'id',
            'date_joined',
            'role',
            'is_active',
        )

    def get_full_name(self, obj):
        return obj.get_full_name()

    def validate_phone(self, value):
        return unique_phone(value, self.instance)


class AdminUserSerializer(UserSerializer):
    """Admin serializer allows role and active status updates."""

    class Meta(UserSerializer.Meta):
        read_only_fields = (
            'id',
            'date_joined',
        )


class RegisterSerializer(serializers.ModelSerializer):

    password = serializers.CharField(
        write_only=True,
        validators=[validate_password]
    )

    password_confirm = serializers.CharField(write_only=True)

    role = serializers.CharField(read_only=True)

    class Meta:
        model = User

        fields = (
            'id',
            'username',
            'email',
            'password',
            'password_confirm',
            'first_name',
            'last_name',
            'role',
            'phone',
            'address',
        )

        extra_kwargs = {
            'phone': {'required': False},
            'address': {'required': False},
        }

    def validate_phone(self, value):
        return unique_phone(value)

    def validate(self, attrs):

        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError({
                "password": "Passwords do not match"
            })

        if User.objects.filter(email=attrs['email']).exists():
            raise serializers.ValidationError({
                "email": "Email already exists"
            })

        return attrs

    def create(self, validated_data):

        validated_data.pop('password_confirm')

        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data['email'],
            password=validated_data['password'],
            first_name=validated_data['first_name'],
            last_name=validated_data['last_name'],
            role=validated_data.get('role', 'patient'),
            phone=validated_data.get('phone', ''),
            address=validated_data.get('address', ''),
        )

        return user


class LoginSerializer(serializers.Serializer):

    identifier = serializers.CharField(
        required=False,
        help_text='Username, email address or phone number.'
    )

    username = serializers.CharField(
        required=False,
        write_only=True
    )

    password = serializers.CharField(write_only=True)

    remember_me = serializers.BooleanField(
        required=False,
        default=False
    )

    def validate(self, attrs):

        identifier = attrs.get('identifier') or attrs.get('username')

        if not identifier:
            raise serializers.ValidationError({
                "identifier":
                "Enter your username, email address or phone number."
            })

        user = authenticate(
            request=self.context.get('request'),
            identifier=identifier,
            password=attrs['password'],
        )

        if not user:
            raise serializers.ValidationError(
                "Those credentials do not match an account."
            )

        attrs['user'] = user

        return attrs


class PasswordResetRequestSerializer(serializers.Serializer):

    identifier = serializers.CharField(
        help_text='Username, email address or phone number.'
    )


class PasswordResetConfirmSerializer(serializers.Serializer):

    uid = serializers.CharField()
    token = serializers.CharField()

    new_password = serializers.CharField(
        write_only=True,
        validators=[validate_password]
    )

    new_password_confirm = serializers.CharField(
        write_only=True
    )

    INVALID_LINK = (
        'This reset link is invalid or has expired. '
        'Request a new one.'
    )

    def validate(self, attrs):

        if attrs['new_password'] != attrs['new_password_confirm']:
            raise serializers.ValidationError({
                "new_password": "Passwords do not match"
            })

        user = self._user_from_uid(attrs['uid'])

        if user is None or not default_token_generator.check_token(
            user,
            attrs['token']
        ):
            raise serializers.ValidationError({
                "token": self.INVALID_LINK
            })

        attrs['user'] = user

        return attrs

    @staticmethod
    def _user_from_uid(uid):

        try:
            decoded_uid = urlsafe_base64_decode(uid).decode()
            return User.objects.get(pk=decoded_uid)

        except (
            User.DoesNotExist,
            TypeError,
            ValueError,
            OverflowError
        ):
            return None


class ChangePasswordSerializer(serializers.Serializer):

    old_password = serializers.CharField(write_only=True)

    new_password = serializers.CharField(
        write_only=True,
        validators=[validate_password]
    )

    new_password_confirm = serializers.CharField(
        write_only=True
    )

    def validate(self, attrs):

        if attrs['new_password'] != attrs['new_password_confirm']:
            raise serializers.ValidationError({
                "new_password": "Passwords do not match"
            })

        return attrs
