"""Regression tests for appointment ownership.

Previously AppointmentViewSet declared no get_permissions at all, so any
authenticated user could book in another patient's name, re-target an existing
appointment, or delete one.
"""

from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APITestCase

from appointments.models import Appointment
from authentication.tests.factories import (
    make_appointment, make_doctor, make_patient, make_user,
)


class AppointmentOwnershipTests(APITestCase):
    url = '/api/appointments/'

    def setUp(self):
        self.patient = make_patient('patient1')
        self.other_patient = make_patient('patient2')
        self.doctor = make_doctor('doctor1')
        self.receptionist = make_user('reception1', 'receptionist')

    def booking_payload(self, patient, **extra):
        data = {
            'patient_id': patient.id,
            'doctor_id': self.doctor.id,
            'appointment_date': (timezone.now() + timedelta(days=1)).isoformat(),
            'reason': 'Chest pain',
        }
        data.update(extra)
        return data

    def test_patient_can_book_for_themselves(self):
        self.client.force_authenticate(self.patient.user)
        response = self.client.post(
            self.url, self.booking_payload(self.patient), format='json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['patient'], self.patient.id)

    def test_patient_booking_for_another_is_pinned_to_themselves(self):
        """Passing someone else's patient_id must not book in their name."""
        self.client.force_authenticate(self.patient.user)
        response = self.client.post(
            self.url, self.booking_payload(self.other_patient), format='json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['patient'], self.patient.id)
        self.assertFalse(
            Appointment.objects.filter(patient=self.other_patient).exists())

    def test_receptionist_can_book_on_behalf_of_a_patient(self):
        self.client.force_authenticate(self.receptionist)
        response = self.client.post(
            self.url, self.booking_payload(self.other_patient), format='json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['patient'], self.other_patient.id)

    def test_doctor_cannot_create_appointments(self):
        self.client.force_authenticate(self.doctor.user)
        response = self.client.post(
            self.url, self.booking_payload(self.patient), format='json')
        self.assertEqual(response.status_code, 403)

    def test_patient_cannot_see_another_patients_appointment(self):
        appointment = make_appointment(self.other_patient, self.doctor)
        self.client.force_authenticate(self.patient.user)
        response = self.client.get(f'{self.url}{appointment.id}/')
        self.assertEqual(response.status_code, 404)

    def test_patient_cannot_reassign_their_appointment(self):
        appointment = make_appointment(self.patient, self.doctor)
        self.client.force_authenticate(self.patient.user)
        self.client.patch(
            f'{self.url}{appointment.id}/',
            {'patient_id': self.other_patient.id}, format='json')
        appointment.refresh_from_db()
        self.assertEqual(appointment.patient_id, self.patient.id)

    def test_patient_cannot_delete_an_appointment(self):
        appointment = make_appointment(self.patient, self.doctor)
        self.client.force_authenticate(self.patient.user)
        response = self.client.delete(f'{self.url}{appointment.id}/')
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Appointment.objects.filter(id=appointment.id).exists())

    def test_receptionist_can_delete_an_appointment(self):
        appointment = make_appointment(self.patient, self.doctor)
        self.client.force_authenticate(self.receptionist)
        response = self.client.delete(f'{self.url}{appointment.id}/')
        self.assertEqual(response.status_code, 204)

    def test_patient_cannot_cancel_another_patients_appointment(self):
        appointment = make_appointment(self.other_patient, self.doctor)
        self.client.force_authenticate(self.patient.user)
        response = self.client.post(f'{self.url}{appointment.id}/cancel/')
        self.assertIn(response.status_code, (403, 404))
        appointment.refresh_from_db()
        self.assertNotEqual(appointment.status, 'cancelled')

    def test_patient_can_cancel_their_own_appointment(self):
        appointment = make_appointment(self.patient, self.doctor)
        self.client.force_authenticate(self.patient.user)
        response = self.client.post(f'{self.url}{appointment.id}/cancel/')
        self.assertEqual(response.status_code, 200)
        appointment.refresh_from_db()
        self.assertEqual(appointment.status, 'cancelled')
