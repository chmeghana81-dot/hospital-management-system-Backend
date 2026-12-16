"""Medicine listing, search and stock filters."""

from rest_framework.test import APITestCase

from authentication.tests.factories import make_medicine, make_user


class MedicineSearchTests(APITestCase):
    url = '/api/medicines/'

    def setUp(self):
        self.user = make_user('admin1', 'admin')
        self.client.force_authenticate(self.user)
        make_medicine('Paracetamol', stock=100)
        make_medicine('Ibuprofen', stock=0)
        amox = make_medicine('Amoxicillin', stock=40)
        amox.description = 'Antibiotic for bacterial infections'
        amox.save()

    def test_search_matches_on_name(self):
        response = self.client.get(self.url, {'search': 'para'})
        self.assertEqual(response.status_code, 200)
        names = [row['name'] for row in response.data['results']]
        self.assertEqual(names, ['Paracetamol'])

    def test_search_matches_on_description(self):
        response = self.client.get(self.url, {'search': 'antibiotic'})
        names = [row['name'] for row in response.data['results']]
        self.assertEqual(names, ['Amoxicillin'])

    def test_search_results_stay_paginated(self):
        """The search/ action returns a bare list; the list endpoint must not."""
        response = self.client.get(self.url, {'search': 'o'})
        self.assertIn('count', response.data)
        self.assertIn('results', response.data)

    def test_search_with_no_match_is_empty_not_an_error(self):
        response = self.client.get(self.url, {'search': 'zzzznotamedicine'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 0)

    def test_search_combines_with_the_stock_filter(self):
        response = self.client.get(self.url, {'search': 'o', 'in_stock': 'false'})
        names = [row['name'] for row in response.data['results']]
        self.assertEqual(names, ['Ibuprofen'])

    def test_dedicated_search_action_still_works(self):
        """The assignment lists it as its own endpoint, so it is kept."""
        response = self.client.get(f'{self.url}search/', {'q': 'para'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual([row['name'] for row in response.data], ['Paracetamol'])


class AppointmentFilterTests(APITestCase):
    """Filtering by doctor and patient, which the UI now exposes."""

    url = '/api/appointments/'

    def setUp(self):
        from authentication.tests.factories import (
            make_appointment, make_doctor, make_patient,
        )
        self.staff = make_user('reception1', 'receptionist')
        self.patient_a = make_patient('patienta')
        self.patient_b = make_patient('patientb')
        self.doctor_a = make_doctor('doctora')
        self.doctor_b = make_doctor('doctorb')

        make_appointment(self.patient_a, self.doctor_a, days_ahead=1)
        make_appointment(self.patient_b, self.doctor_b, days_ahead=2)
        make_appointment(self.patient_a, self.doctor_b, days_ahead=3)

        self.client.force_authenticate(self.staff)

    def test_filter_by_doctor(self):
        response = self.client.get(self.url, {'doctor_id': self.doctor_b.id})
        self.assertEqual(response.data['count'], 2)

    def test_filter_by_patient(self):
        response = self.client.get(self.url, {'patient_id': self.patient_a.id})
        self.assertEqual(response.data['count'], 2)

    def test_filters_combine(self):
        response = self.client.get(self.url, {
            'doctor_id': self.doctor_b.id,
            'patient_id': self.patient_a.id,
        })
        self.assertEqual(response.data['count'], 1)

    def test_unfiltered_returns_everything(self):
        self.assertEqual(self.client.get(self.url).data['count'], 3)
