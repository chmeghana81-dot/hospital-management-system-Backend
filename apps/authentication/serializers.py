"""Authentication serializers."""

from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_decode
from rest_framework import serializers

from .backends import users_with_phone
from .models import User


def unique_phone(value, instance=None):
    """A phone number is a login identifier, so it has to name one account.

    Checked here rather than with a database constraint: blank is the norm for
    accounts created by staff, and a partial unique index would surface a
    collision as a 500 on the profile endpoint instead of a field error.
    """
    value = (value or '').strip()
    if not value:
        return value
    clashes = users_with_phone(value)
    if instance is not None:
        clashes = clashes.exclude(pk=instance.pk)
    if clashes.exists():
        raise serializers.ValidationError(
            'This phone number is already registered to another account.')
    return value


class UserSerializer(serializers.ModelSerializer):
    """Default user representation. `role` is read-only here so that a user can
    never grant themselves a privilege level through their own profile."""
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ('id', 'username', 'email', 'first_name', 'last_name',
                  'full_name', 'role', 'phone', 'address', 'profile_picture',
                  'is_active', 'date_joined')
        read_only_fields = ('id', 'date_joined', 'role', 'is_active')

    def get_full_name(self, obj) -> str:
        return obj.get_full_name()

    def validate_phone(self, value):
        return unique_phone(value, self.instance)


class AdminUserSerializer(UserSerializer):
    """Same shape as UserSerializer, but `role` and `is_active` are writable.
    Only ever used by admin-gated actions on UserViewSet."""

    class Meta(UserSerializer.Meta):
        read_only_fields = ('id', 'date_joined')


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, validators=[validate_password])
    password_confirm = serializers.CharField(write_only=True)
    # Self-registration always produces a patient. Staff accounts (admin,
    # doctor, receptionist) are created by an admin or via createsuperuser.
    role = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = ('id', 'username', 'email', 'password', 'password_confirm',
                  'first_name', 'last_name', 'role', 'phone', 'address')
        extra_kwargs = {
            'phone': {'required': False},
            'address': {'required': False},
        }

    def validate_phone(self, value):
        return unique_phone(value)

    def validate(self, attrs):
        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError({"password": "Passwords do not match"})

        # Check if email already exists
        if User.objects.filter(email=attrs['email']).exists():
            raise serializers.ValidationError({"email": "Email already exists"})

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
    """`identifier` is a username, an email address or a phone number.

    `username` is still accepted so clients written against the earlier shape
    keep working; whichever arrives is resolved the same way.
    """
    identifier = serializers.CharField(
        required=False,
        help_text='Username, email address or phone number.')
    username = serializers.CharField(required=False, write_only=True)
    password = serializers.CharField(write_only=True)
    remember_me = serializers.BooleanField(
        required=False, default=False,
        help_text='Keep the session alive past the browser session.')

    def validate(self, attrs):
        identifier = attrs.get('identifier') or attrs.get('username')
        if not identifier:
            raise serializers.ValidationError({
                "identifier":
                    "Enter your username, email address or phone number.",
            })

        user = authenticate(
            request=self.context.get('request'),
            identifier=identifier,
            password=attrs['password'],
        )
        if not user:
            # One message for every failure. Separating "no such account" from
            # "wrong password" -- or from "account disabled", as this used to
            # -- hands out a way to test which accounts exist.
            raise serializers.ValidationError(
                "Those credentials do not match an account.")

        attrs['user'] = user
        return attrs


class PasswordResetRequestSerializer(serializers.Serializer):
    """Takes the same identifier as login, so a person who has forgotten their
    password does not also have to remember which field they signed up with."""
    identifier = serializers.CharField(
        help_text='Username, email address or phone number.')


class PasswordResetConfirmSerializer(serializers.Serializer):
    """The other half of the emailed link: `uid` and `token` come from its
    query string, the passwords from the form."""
    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField(write_only=True,
                                         validators=[validate_password])
    new_password_confirm = serializers.CharField(write_only=True)

    INVALID_LINK = ('This reset link is invalid or has expired. '
                    'Request a new one.')

    def validate(self, attrs):
        if attrs['new_password'] != attrs['new_password_confirm']:
            raise serializers.ValidationError(
                {"new_password": "Passwords do not match"})

        user = self._user_from_uid(attrs['uid'])
        # check_token() hashes in the current password, so a link is spent the
        # moment it is used and dead if the password changed some other way.
        if user is None or not default_token_generator.check_token(
                user, attrs['token']):
            raise serializers.ValidationError({"token": self.INVALID_LINK})

        attrs['user'] = user
        return attrs

    @staticmethod
    def _user_from_uid(uid):
        try:
            return User.objects.get(pk=urlsafe_base64_decode(uid).decode())
        except (User.DoesNotExist, TypeError, ValueError, OverflowError):
            # A tampered uid is a bad link, not a server error.
            return None


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, validators=[validate_password])
    new_password_confirm = serializers.CharField(write_only=True)

    def validate(self, attrs):
        if attrs['new_password'] != attrs['new_password_confirm']:
            raise serializers.ValidationError({"new_password": "Passwords do not match"})
        return attrs
