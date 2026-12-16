"""Regression tests for privilege escalation via the role field.

Both of these were exploitable: `role` was writable on the public registration
serializer and on the self-service profile endpoint.
"""

from rest_framework.test import APITestCase

from authentication.models import User
from authentication.tests.factories import PASSWORD, make_user


class RegistrationRoleTests(APITestCase):
    url = '/api/auth/register/'

    def payload(self, **overrides):
        data = {
            'username': 'newcomer',
            'email': 'newcomer@example.com',
            'password': PASSWORD,
            'password_confirm': PASSWORD,
            'first_name': 'New',
            'last_name': 'Comer',
        }
        data.update(overrides)
        return data

    def test_registration_succeeds_as_patient(self):
        response = self.client.post(self.url, self.payload(), format='json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['user']['role'], 'patient')

    def test_cannot_self_register_as_admin(self):
        response = self.client.post(
            self.url, self.payload(role='admin'), format='json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['user']['role'], 'patient')
        self.assertEqual(User.objects.get(username='newcomer').role, 'patient')

    def test_cannot_self_register_as_doctor(self):
        response = self.client.post(
            self.url, self.payload(role='doctor'), format='json')
        self.assertEqual(User.objects.get(username='newcomer').role, 'patient')

    def test_registered_patient_gets_a_patient_profile(self):
        self.client.post(self.url, self.payload(), format='json')
        user = User.objects.get(username='newcomer')
        self.assertTrue(hasattr(user, 'patient_profile'))


class ProfileRoleTests(APITestCase):
    url = '/api/users/profile/'

    def setUp(self):
        self.user = make_user('patient1', 'patient')

    def test_cannot_promote_self_to_admin(self):
        self.client.force_authenticate(self.user)
        response = self.client.put(self.url, {'role': 'admin'}, format='json')
        self.user.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.user.role, 'patient')

    def test_cannot_activate_self(self):
        self.user.is_active = False
        self.user.save()
        self.client.force_authenticate(self.user)
        self.client.put(self.url, {'is_active': True}, format='json')
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)

    def test_can_still_edit_own_details(self):
        self.client.force_authenticate(self.user)
        response = self.client.put(
            self.url, {'first_name': 'Renamed', 'phone': '+880171111111'},
            format='json')
        self.user.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.user.first_name, 'Renamed')
        self.assertEqual(self.user.phone, '+880171111111')
