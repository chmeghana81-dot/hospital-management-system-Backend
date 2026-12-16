"""Deployment hardening: throttling, token revocation, and query efficiency."""

from django.core.cache import cache
from django.db import connection
from django.test import override_settings
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from authentication.tests.factories import (
    PASSWORD, make_appointment, make_doctor, make_patient, make_user,
)

NEW_PASSWORD = 'An0therSecret!pw'


class ThrottleTests(APITestCase):
    """Rate limits use the cache, so each test starts from a clean slate."""

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    def test_repeated_failed_logins_are_throttled(self):
        """Exercises the configured rate directly.

        override_settings cannot lower it: SimpleRateThrottle binds
        THROTTLE_RATES as a class attribute at import time, so a settings
        override never reaches it.
        """
        from rest_framework.settings import api_settings

        limit, _, _ = api_settings.DEFAULT_THROTTLE_RATES['login'].partition('/')
        codes = [
            self.client.post('/api/auth/login/',
                             {'username': 'nobody', 'password': 'wrong'},
                             format='json').status_code
            for _ in range(int(limit) + 2)
        ]
        self.assertIn(429, codes, f'no 429 in {codes}')
        self.assertEqual(codes[0], 400, 'first attempt should not be throttled')

    def test_login_declares_a_throttle_scope(self):
        from authentication.views import AuthViewSet
        self.assertEqual(
            AuthViewSet.login.kwargs.get('throttle_scope'), 'login')
        self.assertEqual(
            AuthViewSet.register.kwargs.get('throttle_scope'), 'register')
        self.assertEqual(
            AuthViewSet.change_password.kwargs.get('throttle_scope'),
            'password_change')


class PasswordChangeRevocationTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.user = make_user('patient1', 'patient')

    def change_password(self, access):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access}')
        return self.client.post('/api/auth/change_password/', {
            'old_password': PASSWORD,
            'new_password': NEW_PASSWORD,
            'new_password_confirm': NEW_PASSWORD,
        }, format='json')

    def test_old_refresh_token_is_rejected_after_password_change(self):
        old = RefreshToken.for_user(self.user)
        response = self.change_password(str(old.access_token))
        self.assertEqual(response.status_code, 200)

        self.client.credentials()
        refreshed = self.client.post(
            '/api/token/refresh/', {'refresh': str(old)}, format='json')
        self.assertEqual(refreshed.status_code, 401)

    def test_password_change_returns_a_fresh_token_pair(self):
        response = self.change_password(
            str(RefreshToken.for_user(self.user).access_token))
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
        self.assertEqual(self.client.get('/api/users/profile/').status_code, 200)

    def test_wrong_old_password_is_rejected(self):
        self.client.force_authenticate(self.user)
        response = self.client.post('/api/auth/change_password/', {
            'old_password': 'not-the-password',
            'new_password': NEW_PASSWORD,
            'new_password_confirm': NEW_PASSWORD,
        }, format='json')
        self.assertEqual(response.status_code, 400)


class LogoutTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.user = make_user('patient1', 'patient')
        self.client.force_authenticate(self.user)

    def test_logout_requires_a_refresh_token(self):
        response = self.client.post('/api/auth/logout/', {}, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('refresh', response.data)

    def test_logout_rejects_a_malformed_token(self):
        response = self.client.post(
            '/api/auth/logout/', {'refresh': 'not-a-token'}, format='json')
        self.assertEqual(response.status_code, 400)

    def test_logout_blacklists_a_valid_token(self):
        token = RefreshToken.for_user(self.user)
        response = self.client.post(
            '/api/auth/logout/', {'refresh': str(token)}, format='json')
        self.assertEqual(response.status_code, 200)

        self.client.credentials()
        again = self.client.post(
            '/api/token/refresh/', {'refresh': str(token)}, format='json')
        self.assertEqual(again.status_code, 401)


class QueryEfficiencyTests(APITestCase):
    """The appointment list used to cost ~5 queries per row."""

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.admin = make_user('admin1', 'admin')
        patient = make_patient('patient1')
        doctor = make_doctor('doctor1')
        for i in range(10):
            make_appointment(patient, doctor, days_ahead=i + 1)
        self.client.force_authenticate(self.admin)

    def test_appointment_list_is_a_constant_number_of_queries(self):
        with CaptureQueriesContext(connection) as ctx:
            response = self.client.get('/api/appointments/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data['results']), 10)
        self.assertLess(len(ctx.captured_queries), 10,
                        f'{len(ctx.captured_queries)} queries for 10 rows')

    def test_department_list_does_not_count_per_row(self):
        with CaptureQueriesContext(connection) as ctx:
            response = self.client.get('/api/departments/')
        self.assertEqual(response.status_code, 200)
        self.assertLess(len(ctx.captured_queries), 8)


@override_settings(DEBUG=False)
class SecuritySettingsTests(APITestCase):
    def test_cors_is_not_open_to_every_origin(self):
        from django.conf import settings
        self.assertFalse(getattr(settings, 'CORS_ALLOW_ALL_ORIGINS', False))
        self.assertTrue(settings.CORS_ALLOWED_ORIGINS)

    def test_access_tokens_are_short_lived(self):
        from datetime import timedelta
        from django.conf import settings
        self.assertLessEqual(
            settings.SIMPLE_JWT['ACCESS_TOKEN_LIFETIME'], timedelta(hours=1))

    def test_signing_key_is_long_enough_for_hs256(self):
        from django.conf import settings
        self.assertGreaterEqual(len(settings.SIMPLE_JWT['SIGNING_KEY']), 32)
