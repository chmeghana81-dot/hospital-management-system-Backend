"""Scheduling validation.

Previously the API accepted appointments in the past, appointments with
doctors marked unavailable, and near-miss double-bookings -- the clash check
compared exact timestamps, so 60 seconds apart slipped through.
"""

from datetime import timedelta

from django.db.utils import IntegrityError
from django.utils import timezone
from rest_framework.test import APITestCase

from appointments.models import SLOT_DURATION, Appointment
from authentication.tests.factories import make_doctor, make_patient, make_user


class SchedulingRuleTests(APITestCase):
    url = '/api/appointments/'

    def setUp(self):
        self.patient = make_patient('patient1')
        self.other_patient = make_patient('patient2')
        self.doctor = make_doctor('doctor1')
        self.receptionist = make_user('reception1', 'receptionist')
        self.client.force_authenticate(self.receptionist)

    def book(self, when, patient=None):
        return self.client.post(self.url, {
            'patient_id': (patient or self.patient).id,
            'doctor_id': self.doctor.id,
            'appointment_date': when.isoformat(),
            'reason': 'Consultation',
        }, format='json')

    def test_rejects_an_appointment_in_the_past(self):
        response = self.book(timezone.now() - timedelta(days=1))
        self.assertEqual(response.status_code, 400)
        self.assertIn('appointment_date', response.data)

    def test_accepts_an_appointment_in_the_future(self):
        response = self.book(timezone.now() + timedelta(days=1))
        self.assertEqual(response.status_code, 201)

    def test_rejects_booking_with_an_unavailable_doctor(self):
        self.doctor.is_available = False
        self.doctor.save()
        response = self.book(timezone.now() + timedelta(days=1))
        self.assertEqual(response.status_code, 400)

    def test_rejects_an_exact_double_booking(self):
        when = timezone.now() + timedelta(days=1)
        self.assertEqual(self.book(when).status_code, 201)
        self.assertEqual(self.book(when, self.other_patient).status_code, 400)

    def test_rejects_a_near_miss_double_booking(self):
        """60 seconds apart used to be accepted."""
        when = timezone.now() + timedelta(days=1)
        self.assertEqual(self.book(when).status_code, 201)
        response = self.book(when + timedelta(seconds=60), self.other_patient)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Appointment.objects.count(), 1)

    def test_allows_a_booking_outside_the_slot_window(self):
        when = timezone.now() + timedelta(days=1)
        self.assertEqual(self.book(when).status_code, 201)
        later = when + SLOT_DURATION + timedelta(minutes=1)
        self.assertEqual(self.book(later, self.other_patient).status_code, 201)

    def test_a_cancelled_appointment_frees_its_slot(self):
        when = timezone.now() + timedelta(days=1)
        first = self.book(when)
        Appointment.objects.filter(id=first.data['id']).update(status='cancelled')
        self.assertEqual(self.book(when, self.other_patient).status_code, 201)

    def test_database_constraint_blocks_a_duplicate_active_slot(self):
        """Backstop if two requests race past serializer validation."""
        when = timezone.now() + timedelta(days=1)
        Appointment.objects.create(
            patient=self.patient, doctor=self.doctor,
            appointment_date=when, status='pending')
        with self.assertRaises(IntegrityError):
            Appointment.objects.create(
                patient=self.other_patient, doctor=self.doctor,
                appointment_date=when, status='pending')


class OrderingTests(APITestCase):
    """Pagination was non-deterministic: no model declared an ordering."""

    def test_appointments_are_returned_newest_first(self):
        patient = make_patient('patient1')
        doctor = make_doctor('doctor1')
        admin = make_user('admin1', 'admin')
        base = timezone.now() + timedelta(days=1)
        for offset in (0, 5, 10):
            Appointment.objects.create(
                patient=patient, doctor=doctor,
                appointment_date=base + timedelta(days=offset))

        self.client.force_authenticate(admin)
        response = self.client.get('/api/appointments/')
        dates = [row['appointment_date'] for row in response.data['results']]
        self.assertEqual(dates, sorted(dates, reverse=True))

    def test_every_model_declares_an_ordering(self):
        from django.apps import apps as django_apps
        domains = {'authentication', 'departments', 'doctors', 'patients',
                   'appointments', 'prescriptions', 'billing'}
        unordered = [
            model._meta.label
            for model in django_apps.get_models()
            if model._meta.app_label in domains and not model._meta.ordering
        ]
        self.assertEqual(unordered, [])
