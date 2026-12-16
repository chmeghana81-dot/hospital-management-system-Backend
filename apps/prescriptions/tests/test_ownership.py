"""Regression tests for prescription ownership.

IsAdminOrDoctor checked the role but never that the appointment belonged to the
prescribing doctor, so any doctor could write onto any appointment.
"""

from rest_framework.test import APITestCase

from authentication.tests.factories import (
    make_appointment, make_doctor, make_medicine, make_patient,
    make_prescription, make_user,
)
from prescriptions.models import Prescription


class PrescriptionOwnershipTests(APITestCase):
    url = '/api/prescriptions/'

    def setUp(self):
        self.patient = make_patient('patient1')
        self.doctor = make_doctor('doctor1')
        self.other_doctor = make_doctor('doctor2')
        self.admin = make_user('admin1', 'admin')
        self.medicine = make_medicine()

    def payload(self, appointment):
        return {
            'appointment': appointment.id,
            'diagnosis': 'Influenza',
            'notes': 'Rest and fluids',
            'medicines': [{
                'medicine': self.medicine.id,
                'dosage': '500mg',
                'duration': '7 days',
                'frequency': 'Twice daily',
                'instructions': 'After meals',
            }],
        }

    def test_doctor_can_prescribe_on_own_appointment(self):
        appointment = make_appointment(self.patient, self.doctor)
        self.client.force_authenticate(self.doctor.user)
        response = self.client.post(
            self.url, self.payload(appointment), format='json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(response.data['medicines']), 1)
        self.assertEqual(response.data['medicines'][0]['frequency'], 'Twice daily')

    def test_doctor_cannot_prescribe_on_another_doctors_appointment(self):
        appointment = make_appointment(self.patient, self.other_doctor)
        self.client.force_authenticate(self.doctor.user)
        response = self.client.post(
            self.url, self.payload(appointment), format='json')
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Prescription.objects.exists())

    def test_patient_cannot_write_a_prescription(self):
        appointment = make_appointment(self.patient, self.doctor)
        self.client.force_authenticate(self.patient.user)
        response = self.client.post(
            self.url, self.payload(appointment), format='json')
        self.assertEqual(response.status_code, 403)

    def test_doctor_cannot_edit_another_doctors_prescription(self):
        appointment = make_appointment(self.patient, self.other_doctor)
        prescription = make_prescription(appointment)
        self.client.force_authenticate(self.doctor.user)
        response = self.client.patch(
            f'{self.url}{prescription.id}/',
            {'diagnosis': 'Tampered'}, format='json')
        self.assertIn(response.status_code, (403, 404))
        prescription.refresh_from_db()
        self.assertEqual(prescription.diagnosis, 'Flu')

    def test_admin_can_edit_any_prescription(self):
        appointment = make_appointment(self.patient, self.other_doctor)
        prescription = make_prescription(appointment)
        self.client.force_authenticate(self.admin)
        response = self.client.patch(
            f'{self.url}{prescription.id}/',
            {'diagnosis': 'Corrected'}, format='json')
        self.assertEqual(response.status_code, 200)

    def test_prescription_create_accepts_nested_medicines(self):
        """The nested writer used to require a `prescription` pk that cannot
        exist yet, making this endpoint impossible to use."""
        appointment = make_appointment(self.patient, self.doctor)
        self.client.force_authenticate(self.doctor.user)
        response = self.client.post(
            self.url, self.payload(appointment), format='json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            Prescription.objects.get(id=response.data['id']).medicines.count(), 1)
