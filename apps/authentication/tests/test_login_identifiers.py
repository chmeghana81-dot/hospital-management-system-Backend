"""Signing in by username, email or phone, and the "remember me" lifetime."""

from datetime import timedelta

from django.core.cache import cache
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from authentication.backends import normalize_phone, resolve_user
from authentication.models import User
from authentication.tests.factories import PASSWORD, make_user
from authentication.tokens import REMEMBER_CLAIM, SESSION_REFRESH_LIFETIME


class LoginIdentifierTests(APITestCase):
    url = '/api/auth/login/'

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.user = make_user('alicew', 'patient', phone='+8801700000001')

    def login(self, **payload):
        payload.setdefault('password', PASSWORD)
        return self.client.post(self.url, payload, format='json')

    def test_username_is_accepted(self):
        response = self.login(identifier='alicew')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['user']['username'], 'alicew')

    def test_email_is_accepted(self):
        self.assertEqual(self.login(identifier='alicew@example.com').status_code, 200)

    def test_email_is_matched_case_insensitively(self):
        self.assertEqual(self.login(identifier='AliceW@Example.COM').status_code, 200)

    def test_phone_is_accepted(self):
        self.assertEqual(self.login(identifier='+8801700000001').status_code, 200)

    def test_phone_ignores_the_punctuation_people_type(self):
        self.assertEqual(self.login(identifier='+880 (170) 000-0001').status_code, 200)

    def test_phone_stored_with_punctuation_still_matches(self):
        User.objects.filter(pk=self.user.pk).update(phone='+880 170-000 0002')
        self.assertEqual(self.login(identifier='+8801700000002').status_code, 200)

    def test_surrounding_whitespace_is_forgiven(self):
        self.assertEqual(self.login(identifier='  alicew  ').status_code, 200)

    def test_the_legacy_username_field_still_works(self):
        """Clients written against the earlier API shape must not break."""
        self.assertEqual(self.login(username='alicew').status_code, 200)

    def test_wrong_password_is_rejected(self):
        response = self.login(identifier='alicew', password='not-it')
        self.assertEqual(response.status_code, 400)

    def test_unknown_identifier_is_rejected(self):
        self.assertEqual(self.login(identifier='nobody@example.com').status_code, 400)

    def test_missing_identifier_is_a_field_error(self):
        response = self.client.post(self.url, {'password': PASSWORD}, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('identifier', response.data)

    def test_failures_are_indistinguishable(self):
        """A wrong password, an unknown account and a disabled one must read
        the same, or the endpoint becomes an account-existence oracle."""
        disabled = make_user('bobj', 'patient')
        disabled.is_active = False
        disabled.save()

        messages = {
            str(self.login(identifier='alicew', password='wrong').data),
            str(self.login(identifier='ghost').data),
            str(self.login(identifier='bobj').data),
        }
        self.assertEqual(len(messages), 1, messages)

    def test_inactive_accounts_cannot_sign_in(self):
        self.user.is_active = False
        self.user.save()
        self.assertEqual(self.login(identifier='alicew').status_code, 400)


class PhoneAmbiguityTests(APITestCase):
    """Phone has no database uniqueness constraint, so the resolver has to
    refuse rather than guess."""

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    def test_a_shared_phone_resolves_to_nobody(self):
        one = make_user('one', 'patient', phone='+8801700000001')
        User.objects.filter(pk=make_user('two', 'patient').pk).update(
            phone='+880 170-0000001')

        self.assertIsNone(resolve_user('+8801700000001'))
        # The account is still reachable by its own username.
        self.assertEqual(resolve_user('one'), one)

    def test_blank_phones_never_match(self):
        make_user('one', 'patient')
        make_user('two', 'patient')
        self.assertIsNone(resolve_user(''))
        self.assertIsNone(resolve_user('   '))

    def test_a_letters_only_identifier_is_not_treated_as_a_phone(self):
        self.assertIsNone(resolve_user('not-a-user'))

    def test_normalize_phone_strips_only_punctuation(self):
        self.assertEqual(normalize_phone('+880 (170) 000-0001'), '+8801700000001')


class PhoneUniquenessTests(APITestCase):
    """New collisions are kept out at the serializer, so the ambiguity above
    stays a historical-data problem rather than a growing one."""

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.existing = make_user('alicew', 'patient', phone='+8801700000001')

    def test_registration_rejects_a_taken_phone(self):
        response = self.client.post('/api/auth/register/', {
            'username': 'bobj', 'email': 'bobj@example.com',
            'password': PASSWORD, 'password_confirm': PASSWORD,
            'first_name': 'Bob', 'last_name': 'Jones',
            'phone': '+880 170-000 0001',
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('phone', response.data)

    def test_profile_update_rejects_a_taken_phone(self):
        other = make_user('bobj', 'patient')
        self.client.force_authenticate(other)
        response = self.client.put(
            '/api/users/profile/', {'phone': '+8801700000001'}, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('phone', response.data)

    def test_keeping_your_own_phone_is_not_a_collision(self):
        self.client.force_authenticate(self.existing)
        response = self.client.put(
            '/api/users/profile/',
            {'phone': '+8801700000001', 'address': 'New Street'}, format='json')
        self.assertEqual(response.status_code, 200)


class RememberMeTests(APITestCase):
    url = '/api/auth/login/'

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        make_user('alicew', 'patient')

    def login(self, **payload):
        return self.client.post(
            self.url, {'identifier': 'alicew', 'password': PASSWORD, **payload},
            format='json')

    def lifetime(self, refresh):
        token = RefreshToken(refresh)
        return token['exp'] - token['iat']

    def test_remembered_login_gets_the_full_refresh_lifetime(self):
        from django.conf import settings

        refresh = self.login(remember_me=True).data['refresh']
        self.assertEqual(
            self.lifetime(refresh),
            int(settings.SIMPLE_JWT['REFRESH_TOKEN_LIFETIME'].total_seconds()))

    def test_login_without_remember_me_is_scoped_to_the_session(self):
        refresh = self.login().data['refresh']
        self.assertEqual(self.lifetime(refresh),
                         int(SESSION_REFRESH_LIFETIME.total_seconds()))

    def test_remember_me_defaults_to_off(self):
        """Opt in, not out: a shared machine is the common case at a
        reception desk."""
        self.assertEqual(self.lifetime(self.login().data['refresh']),
                         self.lifetime(self.login(remember_me=False).data['refresh']))

    def test_the_choice_survives_token_rotation(self):
        """ROTATE_REFRESH_TOKENS mints a fresh token on every refresh. It must
        not quietly hand a session login a week-long one."""
        refresh = self.login(remember_me=False).data['refresh']
        rotated = self.client.post(
            '/api/token/refresh/', {'refresh': refresh}, format='json')
        self.assertEqual(rotated.status_code, 200)
        self.assertEqual(self.lifetime(rotated.data['refresh']),
                         int(SESSION_REFRESH_LIFETIME.total_seconds()))

    def test_a_remembered_session_keeps_its_lifetime_across_rotation(self):
        from django.conf import settings

        refresh = self.login(remember_me=True).data['refresh']
        rotated = self.client.post(
            '/api/token/refresh/', {'refresh': refresh}, format='json')
        self.assertEqual(
            self.lifetime(rotated.data['refresh']),
            int(settings.SIMPLE_JWT['REFRESH_TOKEN_LIFETIME'].total_seconds()))

    def test_tokens_issued_before_the_claim_existed_keep_full_lifetime(self):
        legacy = RefreshToken.for_user(User.objects.get(username='alicew'))
        self.assertNotIn(REMEMBER_CLAIM, legacy.payload)

        rotated = self.client.post(
            '/api/token/refresh/', {'refresh': str(legacy)}, format='json')
        self.assertEqual(rotated.status_code, 200)
        self.assertGreater(self.lifetime(rotated.data['refresh']),
                           int(timedelta(days=1).total_seconds()))
