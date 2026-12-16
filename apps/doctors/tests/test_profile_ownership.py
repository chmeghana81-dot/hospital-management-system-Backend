"""Regression tests for profile ownership.

`read_only_fields = ('user',)` never protected the relation, because the
writable `user_id` field targets it via source=. A doctor could PATCH their own
profile onto another user's account -- which failed as an unhandled
IntegrityError (HTTP 500) only when the target already had a profile.
"""

from rest_framework.test import APITestCase

from authentication.tests.factories import make_department, make_doctor, make_user
from doctors.models import Doctor


class DoctorProfileOwnershipTests(APITestCase):
    url = '/api/doctors/my_profile/'

    def setUp(self):
        self.department = make_department('Cardiology')
        self.doctor = make_doctor('doctor1', department=self.department)
        self.other_doctor = make_doctor('doctor2', department=self.department)
        self.spare_user = make_user('doctor3', 'doctor')

    def test_doctor_cannot_reassign_profile_to_an_unclaimed_account(self):
        self.client.force_authenticate(self.doctor.user)
        response = self.client.patch(
            self.url, {'user_id': self.spare_user.id}, format='json')
        self.doctor.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.doctor.user_id, self.doctor.user.id)

    def test_doctor_cannot_reassign_profile_to_a_claimed_account(self):
        """This previously raised IntegrityError and returned a 500."""
        self.client.force_authenticate(self.doctor.user)
        response = self.client.patch(
            self.url, {'user_id': self.other_doctor.user.id}, format='json')
        self.assertLess(response.status_code, 500)
        self.doctor.refresh_from_db()
        self.assertEqual(self.doctor.user_id, self.doctor.user.id)

    def test_doctor_can_still_edit_their_own_profile(self):
        self.client.force_authenticate(self.doctor.user)
        response = self.client.patch(
            self.url,
            {'specialization': 'Interventional Cardiologist',
             'consultation_fee': '2000.00'},
            format='json')
        self.doctor.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.doctor.specialization, 'Interventional Cardiologist')

    def test_admin_creating_a_profile_may_still_set_the_user(self):
        admin = make_user('admin1', 'admin')
        new_user = make_user('doctor4', 'doctor')
        self.client.force_authenticate(admin)
        response = self.client.post('/api/doctors/', {
            'user_id': new_user.id,
            'department': self.department.id,
            'specialization': 'Neurologist',
            'phone': '+880170000009',
            'experience': 3,
            'available_days': ['Monday'],
        }, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Doctor.objects.get(id=response.data['id']).user_id,
                         new_user.id)

    def test_rejects_an_unknown_available_day(self):
        self.client.force_authenticate(self.doctor.user)
        response = self.client.patch(
            self.url, {'available_days': ['Funday']}, format='json')
        self.assertEqual(response.status_code, 400)
