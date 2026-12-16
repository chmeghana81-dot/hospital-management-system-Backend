"""Regression tests for who may settle a bill.

mark_paid/mark_unpaid inherited only IsAuthenticated, and a patient's own bills
are inside their queryset -- so a patient could mark their own bill paid.
"""

from rest_framework.test import APITestCase

from authentication.tests.factories import make_bill, make_patient, make_user
from billing.models import Bill


class BillPaymentAuthorizationTests(APITestCase):
    def setUp(self):
        self.patient = make_patient('patient1')
        self.receptionist = make_user('reception1', 'receptionist')
        self.bill = make_bill(self.patient)

    def url(self, action):
        return f'/api/bills/{self.bill.id}/{action}/'

    def test_patient_cannot_mark_their_own_bill_paid(self):
        self.client.force_authenticate(self.patient.user)
        response = self.client.post(self.url('mark_paid'))
        self.assertEqual(response.status_code, 403)
        self.bill.refresh_from_db()
        self.assertFalse(self.bill.paid)

    def test_receptionist_can_mark_a_bill_paid(self):
        self.client.force_authenticate(self.receptionist)
        response = self.client.post(
            self.url('mark_paid'), {'payment_method': 'card'}, format='json')
        self.assertEqual(response.status_code, 200)
        self.bill.refresh_from_db()
        self.assertTrue(self.bill.paid)
        self.assertEqual(self.bill.payment_method, 'card')
        self.assertIsNotNone(self.bill.payment_date)

    def test_marking_unpaid_clears_the_payment_record(self):
        self.client.force_authenticate(self.receptionist)
        self.client.post(
            self.url('mark_paid'), {'payment_method': 'cash'}, format='json')
        response = self.client.post(self.url('mark_unpaid'))
        self.assertEqual(response.status_code, 200)
        self.bill.refresh_from_db()
        self.assertFalse(self.bill.paid)
        self.assertEqual(self.bill.payment_method, '')
        self.assertIsNone(self.bill.payment_date)

    def test_patient_cannot_mark_their_own_bill_unpaid(self):
        self.bill.paid = True
        self.bill.save()
        self.client.force_authenticate(self.patient.user)
        response = self.client.post(self.url('mark_unpaid'))
        self.assertEqual(response.status_code, 403)

    def test_patient_can_still_read_their_own_bills(self):
        self.client.force_authenticate(self.patient.user)
        response = self.client.get('/api/bills/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)

    def test_bill_rejects_a_negative_amount(self):
        self.client.force_authenticate(self.receptionist)
        response = self.client.post('/api/bills/', {
            'patient': self.patient.id,
            'amount': '-500.00',
            'invoice_number': 'INV-TEST-00002',
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Bill.objects.count(), 1)
