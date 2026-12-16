"""Invoice number allocation.

invoice_number was unique, required and had no default, so the API could not
create a bill at all -- callers had to invent a unique number themselves.
"""

from django.utils import timezone
from rest_framework.test import APITestCase

from authentication.tests.factories import make_patient, make_user
from billing.models import Bill


class InvoiceNumberTests(APITestCase):
    def setUp(self):
        self.patient = make_patient('patient1')
        self.receptionist = make_user('reception1', 'receptionist')

    def test_bill_can_be_created_without_an_invoice_number(self):
        self.client.force_authenticate(self.receptionist)
        response = self.client.post('/api/bills/', {
            'patient': self.patient.id,
            'amount': '250.00',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.data['invoice_number'])

    def test_allocated_numbers_follow_a_yearly_series(self):
        first = Bill.objects.create(patient=self.patient, amount='100.00')
        second = Bill.objects.create(patient=self.patient, amount='200.00')
        year = timezone.now().year
        self.assertEqual(first.invoice_number, f'INV-{year}-00001')
        self.assertEqual(second.invoice_number, f'INV-{year}-00002')

    def test_a_supplied_invoice_number_is_respected(self):
        bill = Bill.objects.create(
            patient=self.patient, amount='100.00',
            invoice_number='LEGACY-0042')
        self.assertEqual(bill.invoice_number, 'LEGACY-0042')

    def test_allocated_numbers_are_unique_across_many_bills(self):
        for _ in range(25):
            Bill.objects.create(patient=self.patient, amount='10.00')
        numbers = list(Bill.objects.values_list('invoice_number', flat=True))
        self.assertEqual(len(numbers), len(set(numbers)))

    def test_saving_an_existing_bill_keeps_its_number(self):
        bill = Bill.objects.create(patient=self.patient, amount='100.00')
        original = bill.invoice_number
        bill.paid = True
        bill.save()
        bill.refresh_from_db()
        self.assertEqual(bill.invoice_number, original)
