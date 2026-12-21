# """Authentication API views."""

# from rest_framework import status, viewsets
# from rest_framework.decorators import action
# from rest_framework.permissions import AllowAny, IsAuthenticated
# from rest_framework.response import Response
# from rest_framework.throttling import ScopedRateThrottle
# from rest_framework_simplejwt.exceptions import TokenError
# from rest_framework_simplejwt.token_blacklist.models import (
#     BlacklistedToken, OutstandingToken,
# )
# from rest_framework_simplejwt.tokens import RefreshToken
# from rest_framework_simplejwt.views import TokenRefreshView

# from doctors.models import Doctor
# from patients.models import Patient

# from .backends import resolve_user
# from .emails import send_password_reset
# from .models import User
# from .permissions import IsAdmin
# from .serializers import (
#     ChangePasswordSerializer, LoginSerializer, PasswordResetConfirmSerializer,
#     PasswordResetRequestSerializer, RegisterSerializer, UserSerializer,
# )
# from .tokens import SessionTokenRefreshSerializer, remembered, token_pair

# # Deliberately says nothing about whether the account exists. See password_reset.
# RESET_REQUESTED = (
#     'If that account exists, a reset link is on its way to the email address '
#     'on file.'
# )


# class SessionTokenRefreshView(TokenRefreshView):
#     """Standard refresh, except it preserves the "remember me" lifetime."""
#     serializer_class = SessionTokenRefreshSerializer


# def revoke_outstanding_tokens(user):
#     """Blacklist every refresh token the user still holds.

#     Access tokens already issued cannot be revoked -- they stay valid until
#     they expire, which is why ACCESS_TOKEN_LIFETIME is short.
#     """
#     for token in OutstandingToken.objects.filter(user=user):
#         BlacklistedToken.objects.get_or_create(token=token)


# class AuthViewSet(viewsets.GenericViewSet):
#     permission_classes = [AllowAny]
#     throttle_classes = [ScopedRateThrottle]
#     # Must exist on the class for @action(throttle_scope=...) to override it --
#     # DRF's as_view() rejects initkwargs that are not already attributes.
#     # ScopedRateThrottle lets a request through when the scope is None, so
#     # unscoped actions (logout, token_refresh) are unthrottled here.
#     throttle_scope = None

#     # Gives drf-spectacular a request body per route; without it the whole
#     # viewset is dropped from the published schema.
#     action_serializers = {
#         'register': RegisterSerializer,
#         'login': LoginSerializer,
#         'change_password': ChangePasswordSerializer,
#         'password_reset': PasswordResetRequestSerializer,
#         'password_reset_confirm': PasswordResetConfirmSerializer,
#         'token_refresh': SessionTokenRefreshSerializer,
#     }

#     def get_serializer_class(self):
#         return self.action_serializers.get(self.action, UserSerializer)

#     @action(detail=False, methods=['post'], throttle_scope='register')
#     def register(self, request):
#         serializer = RegisterSerializer(data=request.data)
#         if serializer.is_valid():
#             user = serializer.save()

#             # Create corresponding profile based on role
#             if user.role == 'doctor':
#                 Doctor.objects.create(
#                     user=user,
#                     specialization='General',
#                     phone='',
#                     experience=0
#                 )
#             elif user.role == 'patient':
#                 Patient.objects.create(
#                     user=user,
#                     age=0,
#                     gender='O',
#                     blood_group='O+',
#                     address='',
#                     phone=''
#                 )

#             # Someone who just typed their details twice is on the machine
#             # they mean to use, so the new account is remembered.
#             return Response({
#                 'user': UserSerializer(user).data,
#                 **token_pair(user, remember=True),
#             }, status=status.HTTP_201_CREATED)
#         return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

#     @action(detail=False, methods=['post'], throttle_scope='login')
#     def login(self, request):
#         serializer = LoginSerializer(data=request.data,
#                                      context=self.get_serializer_context())
#         if serializer.is_valid():
#             user = serializer.validated_data['user']
#             return Response({
#                 'user': UserSerializer(user).data,
#                 **token_pair(
#                     user, remember=serializer.validated_data['remember_me']),
#             })
#         return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

#     @action(detail=False, methods=['post'], throttle_scope='password_reset')
#     def password_reset(self, request):
#         """Emails a reset link. Always answers the same way.

#         Reporting "no such account" here would turn the endpoint into a free
#         directory of who is treated at this hospital, which is worse than the
#         mild confusion of a typo going unremarked.
#         """
#         serializer = PasswordResetRequestSerializer(data=request.data)
#         serializer.is_valid(raise_exception=True)

#         user = resolve_user(serializer.validated_data['identifier'])
#         if user is not None and user.is_active:
#             send_password_reset(user)

#         return Response({'message': RESET_REQUESTED})

#     @action(detail=False, methods=['post'], throttle_scope='password_reset')
#     def password_reset_confirm(self, request):
#         serializer = PasswordResetConfirmSerializer(data=request.data)
#         serializer.is_valid(raise_exception=True)

#         user = serializer.validated_data['user']
#         user.set_password(serializer.validated_data['new_password'])
#         user.save()

#         # Whoever forced the reset -- the owner or a thief holding a stolen
#         # token -- every session opened before this moment is now cut off.
#         revoke_outstanding_tokens(user)

#         return Response({'message': 'Password reset. You can sign in now.'})

#     @action(detail=False, methods=['post'], permission_classes=[IsAuthenticated])
#     def logout(self, request):
#         refresh_token = request.data.get('refresh')
#         if not refresh_token:
#             return Response(
#                 {"refresh": "This field is required."},
#                 status=status.HTTP_400_BAD_REQUEST
#             )
#         try:
#             RefreshToken(refresh_token).blacklist()
#         except TokenError:
#             # Catch only token problems -- a bare `except Exception` here used
#             # to turn programming errors into 400s and leak their messages.
#             return Response(
#                 {"refresh": "Token is invalid or already blacklisted."},
#                 status=status.HTTP_400_BAD_REQUEST
#             )
#         return Response({"message": "Logged out successfully"})

#     @action(detail=False, methods=['post'])
#     def token_refresh(self, request):
#         serializer = SessionTokenRefreshSerializer(data=request.data)
#         if serializer.is_valid():
#             return Response(serializer.validated_data)
#         return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

#     @action(detail=False, methods=['post'], permission_classes=[IsAuthenticated],
#             throttle_scope='password_change')
#     def change_password(self, request):
#         serializer = ChangePasswordSerializer(data=request.data)
#         if serializer.is_valid():
#             user = request.user
#             if not user.check_password(serializer.validated_data['old_password']):
#                 return Response(
#                     {"old_password": "Incorrect password"},
#                     status=status.HTTP_400_BAD_REQUEST
#                 )
#             user.set_password(serializer.validated_data['new_password'])
#             user.save()

#             # Someone changing their password because it was stolen needs the
#             # thief logged out, so every existing session is revoked and the
#             # caller is handed a fresh pair.
#             revoke_outstanding_tokens(user)
#             return Response({
#                 "message": "Password changed successfully",
#                 **token_pair(user, remember=remembered(request)),
#             })
#         return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# class UserViewSet(viewsets.ModelViewSet):
#     queryset = User.objects.all()
#     serializer_class = UserSerializer
#     permission_classes = [IsAuthenticated]

#     def get_permissions(self):
#         if self.action in ['create', 'update', 'partial_update', 'destroy']:
#             return [IsAdmin()]
#         return [IsAuthenticated()]

#     @action(detail=False, methods=['get', 'put'])
#     def profile(self, request):
#         if request.method == 'GET':
#             serializer = self.get_serializer(request.user)
#             return Response(serializer.data)
#         else:
#             serializer = self.get_serializer(
#                 request.user,
#                 data=request.data,
#                 partial=True
#             )
#             if serializer.is_valid():
#                 serializer.save()
#                 return Response(serializer.data)
#             return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

"""Authentication API views."""

from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import (
    BlacklistedToken, OutstandingToken,
)
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from doctors.models import Doctor
from patients.models import Patient

from .backends import resolve_user
from .emails import send_password_reset
from .models import User
from .permissions import IsAdmin
from .serializers import (
    AdminUserSerializer,
    ChangePasswordSerializer,
    LoginSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    RegisterSerializer,
    UserSerializer,
)
from .tokens import SessionTokenRefreshSerializer, remembered, token_pair


RESET_REQUESTED = (
    'If that account exists, a reset link is on its way to the email address '
    'on file.'
)


class SessionTokenRefreshView(TokenRefreshView):
    """Standard refresh, except it preserves the remember me lifetime."""
    serializer_class = SessionTokenRefreshSerializer


def revoke_outstanding_tokens(user):
    """Blacklist every refresh token the user still holds."""
    for token in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=token)


class AuthViewSet(viewsets.GenericViewSet):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = None

    action_serializers = {
        'register': RegisterSerializer,
        'login': LoginSerializer,
        'change_password': ChangePasswordSerializer,
        'password_reset': PasswordResetRequestSerializer,
        'password_reset_confirm': PasswordResetConfirmSerializer,
        'token_refresh': SessionTokenRefreshSerializer,
    }

    def get_serializer_class(self):
        return self.action_serializers.get(self.action, UserSerializer)

    @action(detail=False, methods=['post'], throttle_scope='register')
    def register(self, request):
        serializer = RegisterSerializer(data=request.data)

        if serializer.is_valid():
            user = serializer.save()

            if user.role == 'doctor':
                Doctor.objects.create(
                    user=user,
                    specialization='General',
                    phone='',
                    experience=0
                )

            elif user.role == 'patient':
                Patient.objects.create(
                    user=user,
                    age=0,
                    gender='O',
                    blood_group='O+',
                    address='',
                    phone=''
                )

            return Response({
                'user': UserSerializer(user).data,
                **token_pair(user, remember=True),
            }, status=status.HTTP_201_CREATED)

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )

    @action(detail=False, methods=['post'], throttle_scope='login')
    def login(self, request):
        serializer = LoginSerializer(
            data=request.data,
            context=self.get_serializer_context()
        )

        if serializer.is_valid():
            user = serializer.validated_data['user']

            return Response({
                'user': UserSerializer(user).data,
                **token_pair(
                    user,
                    remember=serializer.validated_data['remember_me']
                ),
            })

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )

    @action(detail=False, methods=['post'], throttle_scope='password_reset')
    def password_reset(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = resolve_user(serializer.validated_data['identifier'])

        if user is not None and user.is_active:
            send_password_reset(user)

        return Response({'message': RESET_REQUESTED})

    @action(detail=False, methods=['post'], throttle_scope='password_reset')
    def password_reset_confirm(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = serializer.validated_data['user']
        user.set_password(serializer.validated_data['new_password'])
        user.save()

        revoke_outstanding_tokens(user)

        return Response({
            'message': 'Password reset. You can sign in now.'
        })

    @action(
        detail=False,
        methods=['post'],
        permission_classes=[IsAuthenticated]
    )
    def logout(self, request):
        refresh_token = request.data.get('refresh')

        if not refresh_token:
            return Response(
                {"refresh": "This field is required."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            RefreshToken(refresh_token).blacklist()

        except TokenError:
            return Response(
                {"refresh": "Token is invalid or already blacklisted."},
                status=status.HTTP_400_BAD_REQUEST
            )

        return Response({
            "message": "Logged out successfully"
        })

    @action(detail=False, methods=['post'])
    def token_refresh(self, request):
        serializer = SessionTokenRefreshSerializer(data=request.data)

        if serializer.is_valid():
            return Response(serializer.validated_data)

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )

    @action(
        detail=False,
        methods=['post'],
        permission_classes=[IsAuthenticated],
        throttle_scope='password_change'
    )
    def change_password(self, request):
        serializer = ChangePasswordSerializer(data=request.data)

        if serializer.is_valid():
            user = request.user

            if not user.check_password(
                serializer.validated_data['old_password']
            ):
                return Response(
                    {"old_password": "Incorrect password"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            user.set_password(
                serializer.validated_data['new_password']
            )
            user.save()

            revoke_outstanding_tokens(user)

            return Response({
                "message": "Password changed successfully",
                **token_pair(
                    user,
                    remember=remembered(request)
                ),
            })

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )


class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]

    def get_permissions(self):
        if self.action in [
            'create',
            'update',
            'partial_update',
            'destroy'
        ]:
            return [IsAdmin()]

        return [IsAuthenticated()]

    def get_serializer_class(self):
        if self.action in [
            'create',
            'update',
            'partial_update'
        ]:
            return AdminUserSerializer

        return UserSerializer

    @action(detail=False, methods=['get', 'put'])
    def profile(self, request):
        if request.method == 'GET':
            serializer = self.get_serializer(request.user)
            return Response(serializer.data)

        serializer = self.get_serializer(
            request.user,
            data=request.data,
            partial=True
        )

        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )
