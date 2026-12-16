"""Issuing JWTs, and the lifetime that "remember me" buys.

A login that was not remembered gets a refresh token that expires in hours
rather than a week, so the server stops honouring it even if a copy outlives
the browser tab it was meant to live in.
"""

from datetime import timedelta

from django.conf import settings
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.utils import datetime_from_epoch

REMEMBER_CLAIM = 'remember'

SESSION_REFRESH_LIFETIME = getattr(
    settings, 'SESSION_REFRESH_TOKEN_LIFETIME', timedelta(hours=12))


def issue_tokens(user, remember=False):
    """A refresh token for `user`, scoped to the browser session unless
    they asked to be remembered."""
    refresh = RefreshToken.for_user(user)
    refresh[REMEMBER_CLAIM] = bool(remember)

    if not remember:
        refresh.set_exp(lifetime=SESSION_REFRESH_LIFETIME)
        # for_user() already wrote the outstanding-token row using the default
        # expiry; bring it back in step so `flushexpiredtokens` stays honest.
        OutstandingToken.objects.filter(
            jti=refresh[api_settings.JTI_CLAIM]
        ).update(expires_at=datetime_from_epoch(refresh['exp']))

    return refresh


def token_pair(user, remember=False):
    """The two strings a client needs, ready to drop into a response body."""
    refresh = issue_tokens(user, remember)
    return {'refresh': str(refresh), 'access': str(refresh.access_token)}


def remembered(request):
    """Whether the token the caller presented came from a remembered login.

    Custom claims are copied onto the access token when it is derived from the
    refresh token, so the flag is readable from whichever one is in hand. Falls
    back to True for tokens minted before the claim existed, and for
    force_authenticate() in tests, so re-issuing never shortens a session by
    accident.
    """
    token = getattr(request, 'auth', None)
    if token is None:
        return True
    try:
        return bool(token.get(REMEMBER_CLAIM, True))
    except (AttributeError, TypeError):
        return True


class SessionTokenRefreshSerializer(TokenRefreshSerializer):
    """Carries the "remember me" choice across rotation.

    ROTATE_REFRESH_TOKENS hands back a brand new refresh token on every use,
    built with the default lifetime. Without re-applying the shorter one here,
    the very first refresh would quietly promote a session-only login into a
    week-long one.
    """

    def validate(self, attrs):
        incoming = self.token_class(attrs['refresh'])
        # Tokens minted before this claim existed keep the full lifetime.
        remember = bool(incoming.get(REMEMBER_CLAIM, True))

        data = super().validate(attrs)

        if not remember and 'refresh' in data:
            rotated = self.token_class(data['refresh'])
            rotated.set_exp(lifetime=SESSION_REFRESH_LIFETIME)
            data['refresh'] = str(rotated)

        return data
