"""Signing in with a username, an email address or a phone number.

Django's ModelBackend only ever looks at USERNAME_FIELD. This backend widens
that to the three things a person actually remembers about their account,
while keeping ModelBackend's permission plumbing intact.
"""

from django.contrib.auth.backends import ModelBackend
from django.db.models import F, Value
from django.db.models.functions import Replace

from .models import User

# Punctuation people type inside phone numbers that carries no meaning.
PHONE_NOISE = ' -().'


def normalize_phone(value):
    """`+880 170-000 0001` and `+8801700000001` are the same number."""
    return ''.join(ch for ch in (value or '') if ch not in PHONE_NOISE)


def _stored_phone_normalized():
    """normalize_phone() as a SQL expression.

    Stored numbers were typed by people too, so the comparison has to strip
    both sides rather than only the input.
    """
    expression = F('phone')
    for character in PHONE_NOISE:
        expression = Replace(expression, Value(character), Value(''))
    return expression


def users_with_phone(number):
    """Every account whose phone is `number`, however either was punctuated."""
    digits = normalize_phone(number).strip()
    if not digits:
        return User.objects.none()
    return (
        User.objects.exclude(phone='')
        .annotate(stored_phone=_stored_phone_normalized())
        .filter(stored_phone=digits)
    )


def _only(queryset):
    """The single row in `queryset`, or None if it is empty or ambiguous.

    Refusing an ambiguous match is deliberate. `phone` carries no database
    uniqueness constraint -- blank is the norm for staff-created accounts, and
    a partial unique index would turn a collision into a 500 on the profile
    endpoint instead of a field error. So two accounts *can* end up sharing a
    number, and picking either one would let one person's password open the
    other's account. Serializer-level validation keeps new collisions out; this
    keeps any historical ones harmless.
    """
    rows = list(queryset[:2])
    return rows[0] if len(rows) == 1 else None


def resolve_user(identifier):
    """Find the account an identifier refers to, or None.

    Fields are tried most specific first. Usernames stay case-sensitive, as
    they are in Django's own ModelBackend; email and phone do not.
    """
    identifier = (identifier or '').strip()
    if not identifier:
        return None

    exact_username = User.objects.filter(username=identifier).first()
    if exact_username is not None:
        return exact_username

    if '@' in identifier:
        return (
            User.objects.filter(email=identifier).first()
            or _only(User.objects.filter(email__iexact=identifier))
        )

    # Only treat it as a phone number if it could be one, so a username made
    # of letters never gets compared against the phone column.
    if normalize_phone(identifier).lstrip('+').isdigit():
        return _only(users_with_phone(identifier))

    return None


class IdentifierBackend(ModelBackend):
    """Authenticates against username, email or phone.

    Accepts the credential under either `identifier` (what the login
    serializer sends) or `username` (what Django's admin and `createsuperuser`
    send), so both paths work through the one backend.
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        identifier = kwargs.get('identifier') or username
        if not identifier or password is None:
            return None

        user = resolve_user(identifier)
        if user is None:
            # Hash something anyway. Without this, an unknown identifier
            # returns measurably faster than a known one with a wrong
            # password, which is enough to enumerate accounts.
            User().set_password(password)
            return None

        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
