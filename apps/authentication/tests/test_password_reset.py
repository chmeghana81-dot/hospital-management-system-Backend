"""Forgotten-password flow: request a link, then spend it."""

from urllib.parse import parse_qs, urlparse

from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.core.cache import cache
from django.test import override_settings
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from authentication.models import User
from authentication.tests.factories import PASSWORD, make_user

NEW_PASSWORD = 'An0therSecret!pw'

REQUEST_URL = '/api/auth/password_reset/'
CONFIRM_URL = '/api/auth/password_reset_confirm/'


def link_parts(message):
    """The uid and token out of the emailed URL."""
    url = next(word for word in message.body.split()
               if 'reset-password' in word)
    query = parse_qs(urlparse(url).query)
    return query['uid'][0], query['token'][0]


class PasswordResetRequestTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        mail.outbox = []
        self.user = make_user('alicew', 'patient', phone='+8801700000001')

    def request_reset(self, identifier):
        return self.client.post(
            REQUEST_URL, {'identifier': identifier}, format='json')

    def test_a_link_is_emailed_to_the_address_on_file(self):
        response = self.request_reset('alicew')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['alicew@example.com'])
        self.assertIn('reset-password', mail.outbox[0].body)

    def test_the_email_address_works_as_the_identifier(self):
        self.assertEqual(self.request_reset('alicew@example.com').status_code, 200)
        self.assertEqual(len(mail.outbox), 1)

    def test_the_phone_number_works_as_the_identifier(self):
        self.assertEqual(self.request_reset('+880 170-000 0001').status_code, 200)
        self.assertEqual(len(mail.outbox), 1)

    def test_an_unknown_account_gets_the_same_answer(self):
        """Anything else turns this into a directory of who is treated here."""
        known = self.request_reset('alicew')
        mail.outbox = []
        unknown = self.request_reset('nobody-at-all')

        self.assertEqual(known.status_code, unknown.status_code)
        self.assertEqual(known.data, unknown.data)
        self.assertEqual(len(mail.outbox), 0, 'no mail for an unknown account')

    def test_a_disabled_account_gets_no_link(self):
        self.user.is_active = False
        self.user.save()
        self.assertEqual(self.request_reset('alicew').status_code, 200)
        self.assertEqual(len(mail.outbox), 0)

    def test_an_empty_identifier_is_a_field_error(self):
        response = self.client.post(REQUEST_URL, {'identifier': ''}, format='json')
        self.assertEqual(response.status_code, 400)

    def test_no_authentication_is_required(self):
        """The whole point is that the caller cannot sign in."""
        self.assertNotEqual(self.request_reset('alicew').status_code, 401)

    @override_settings(FRONTEND_URL='https://hms.example.test/')
    def test_the_link_points_at_the_configured_frontend(self):
        self.request_reset('alicew')
        self.assertIn('https://hms.example.test/reset-password?',
                      mail.outbox[0].body)


class PasswordResetConfirmTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        mail.outbox = []
        self.user = make_user('alicew', 'patient')
        self.client.post(REQUEST_URL, {'identifier': 'alicew'}, format='json')
        self.uid, self.token = link_parts(mail.outbox[0])

    def confirm(self, **overrides):
        payload = {
            'uid': self.uid, 'token': self.token,
            'new_password': NEW_PASSWORD,
            'new_password_confirm': NEW_PASSWORD,
        }
        payload.update(overrides)
        return self.client.post(CONFIRM_URL, payload, format='json')

    def signs_in_with(self, password):
        cache.clear()
        return self.client.post(
            '/api/auth/login/',
            {'identifier': 'alicew', 'password': password},
            format='json').status_code

    def test_a_valid_link_sets_the_new_password(self):
        self.assertEqual(self.confirm().status_code, 200)
        self.assertEqual(self.signs_in_with(NEW_PASSWORD), 200)
        self.assertEqual(self.signs_in_with(PASSWORD), 400)

    def test_a_link_cannot_be_used_twice(self):
        self.assertEqual(self.confirm().status_code, 200)
        second = self.confirm(new_password='Y3tAnother!pw',
                              new_password_confirm='Y3tAnother!pw')
        self.assertEqual(second.status_code, 400)

    def test_a_tampered_token_is_rejected(self):
        response = self.confirm(token='invalid-token')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.signs_in_with(PASSWORD), 200)

    def test_a_tampered_uid_is_rejected_not_crashed(self):
        for uid in ('not-base64!!', 'MTIzNDU2Nzg5', ''):
            with self.subTest(uid=uid):
                self.assertEqual(self.confirm(uid=uid).status_code, 400)

    def test_one_users_token_does_not_open_another_account(self):
        other = make_user('bobj', 'patient')
        from django.utils.encoding import force_bytes
        from django.utils.http import urlsafe_base64_encode

        response = self.confirm(uid=urlsafe_base64_encode(force_bytes(other.pk)))
        self.assertEqual(response.status_code, 400)

    def test_mismatched_passwords_are_rejected(self):
        response = self.confirm(new_password_confirm='something-else')
        self.assertEqual(response.status_code, 400)
        self.assertIn('new_password', response.data)

    def test_a_weak_password_is_rejected(self):
        response = self.confirm(new_password='123', new_password_confirm='123')
        self.assertEqual(response.status_code, 400)
        self.assertIn('new_password', response.data)

    def test_existing_sessions_are_revoked(self):
        """A reset is what someone does when their account is compromised, so
        whoever else is signed in has to be thrown out."""
        stolen = RefreshToken.for_user(self.user)
        self.assertEqual(self.confirm().status_code, 200)

        refreshed = self.client.post(
            '/api/token/refresh/', {'refresh': str(stolen)}, format='json')
        self.assertEqual(refreshed.status_code, 401)

    def test_changing_the_password_elsewhere_kills_an_outstanding_link(self):
        user = User.objects.get(username='alicew')
        user.set_password('Interv3ning!pw')
        user.save()
        self.assertFalse(default_token_generator.check_token(user, self.token))
        self.assertEqual(self.confirm().status_code, 400)
