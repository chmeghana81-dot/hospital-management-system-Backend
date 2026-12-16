"""Field validation restored on the profile models."""

from rest_framework.test import APITestCase

from authentication.tests.factories import make_patient, make_user


class PatientValidationTests(APITestCase):
    def setUp(self):
        self.patient = make_patient('patient1')
        self.admin = make_user('admin1', 'admin')
        self.client.force_authenticate(self.admin)

    def test_rejects_an_implausible_age(self):
        response = self.client.patch(
            f'/api/patients/{self.patient.id}/', {'age': 200}, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('age', response.data)

    def test_accepts_a_plausible_age(self):
        response = self.client.patch(
            f'/api/patients/{self.patient.id}/', {'age': 64}, format='json')
        self.assertEqual(response.status_code, 200)

    def test_rejects_a_negative_age(self):
        response = self.client.patch(
            f'/api/patients/{self.patient.id}/', {'age': -1}, format='json')
        self.assertEqual(response.status_code, 400)


class DoctorValidationTests(APITestCase):
    def setUp(self):
        from authentication.tests.factories import make_doctor
        self.doctor = make_doctor('doctor1')
        self.admin = make_user('admin1', 'admin')
        self.client.force_authenticate(self.admin)

    def test_rejects_a_negative_consultation_fee(self):
        response = self.client.patch(
            f'/api/doctors/{self.doctor.id}/',
            {'consultation_fee': '-100.00'}, format='json')
        self.assertEqual(response.status_code, 400)

    def test_rejects_an_end_time_before_the_start(self):
        response = self.client.patch(
            f'/api/doctors/{self.doctor.id}/',
            {'available_time_start': '17:00', 'available_time_end': '09:00'},
            format='json')
        self.assertEqual(response.status_code, 400)
