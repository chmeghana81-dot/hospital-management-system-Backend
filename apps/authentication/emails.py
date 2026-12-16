"""Account email.

Only one message so far: the password reset link. It points at the SPA route
that collects the new password, not at a Django view, because the frontend
owns every page a person sees.
"""

from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

SUBJECT = 'Reset your Hospital Management System password'

BODY = """Hello {name},

Someone asked to reset the password on your Hospital Management System
account ({username}). Choose a new one here:

{link}

The link works once and expires in about {hours} hour(s). If this wasn't you,
nothing has changed -- you can ignore this message.

-- Hospital Management System
"""


def reset_link(user):
    """The signed, single-use URL sent to the account's email address.

    The token is derived from the current password hash, so using it -- or
    changing the password any other way -- invalidates it.
    """
    query = urlencode({
        'uid': urlsafe_base64_encode(force_bytes(user.pk)),
        'token': default_token_generator.make_token(user),
    })
    return f'{settings.FRONTEND_URL.rstrip("/")}/reset-password?{query}'


def send_password_reset(user):
    """Best effort by design.

    A misconfigured mail server must not turn into a different HTTP response
    for a real address than for an invented one -- that difference is all an
    attacker needs to enumerate accounts.
    """
    if not user.email:
        return
    send_mail(
        subject=SUBJECT,
        message=BODY.format(
            name=user.get_full_name().strip() or user.username,
            username=user.username,
            link=reset_link(user),
            hours=max(1, round(settings.PASSWORD_RESET_TIMEOUT / 3600)),
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=True,
    )
