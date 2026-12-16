"""Reporting endpoints.

Two things matter here: the numbers must be right, and the reports must not be
readable by the people they aggregate over.
"""

from datetime import timedelta
from decimal import Decimal

from django.test.utils import CaptureQueriesContext
from django.db import connection
from django.utils import timezone
from rest_framework.test import APITestCase

from appointments.models import Appointment
from authentication.tests.factories import (
    make_appointment, make_bill, make_department, make_doctor, make_medicine,
    make_patient, make_prescription, make_user,
)
from billing.models import Bill
from prescriptions.models import PrescriptionMedicine


class ReportAccessTests(APITestCase):
    urls = [
        '/api/intelligence/overview/',
        '/api/intelligence/appointments/',
        '/api/intelligence/revenue/',
        '/api/intelligence/doctors/',
        '/api/intelligence/pharmacy/',
    ]

    def setUp(self):
        self.patient = make_patient('patient1')
        self.doctor = make_doctor('doctor1')
        self.admin = make_user('admin1', 'admin')
        self.receptionist = make_user('reception1', 'receptionist')

    def test_admin_can_read_every_report(self):
        self.client.force_authenticate(self.admin)
        for url in self.urls:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_receptionist_can_read_every_report(self):
        self.client.force_authenticate(self.receptionist)
        for url in self.urls:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_patient_cannot_read_reports(self):
        self.client.force_authenticate(self.patient.user)
        for url in self.urls:
            self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_doctor_cannot_read_reports(self):
        self.client.force_authenticate(self.doctor.user)
        for url in self.urls:
            self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_anonymous_cannot_read_reports(self):
        for url in self.urls:
            self.assertIn(self.client.get(url).status_code, (401, 403), url)


class ReportFigureTests(APITestCase):
    def setUp(self):
        self.admin = make_user('admin1', 'admin')
        self.department = make_department('Cardiology')
        self.doctor = make_doctor('doctor1', department=self.department)
        self.patient = make_patient('patient1')
        self.client.force_authenticate(self.admin)

    def test_overview_counts_and_money(self):
        make_appointment(self.patient, self.doctor)
        make_bill(self.patient, amount='300.00', paid=True)
        make_bill(self.patient, amount='120.50', paid=False)

        data = self.client.get('/api/intelligence/overview/').data
        self.assertEqual(data['patients'], 1)
        self.assertEqual(data['doctors'], 1)
        self.assertEqual(data['doctors_available'], 1)
        self.assertEqual(data['appointments_upcoming'], 1)
        self.assertEqual(Decimal(data['revenue_collected']), Decimal('300.00'))
        self.assertEqual(Decimal(data['revenue_outstanding']), Decimal('120.50'))

    def test_overview_reports_zero_not_null_when_empty(self):
        data = self.client.get('/api/intelligence/overview/').data
        self.assertEqual(Decimal(data['revenue_collected']), Decimal('0.00'))
        self.assertEqual(Decimal(data['revenue_outstanding']), Decimal('0.00'))

    def test_appointment_report_groups_by_status_and_department(self):
        make_appointment(self.patient, self.doctor)
        second = make_appointment(self.patient, self.doctor, days_ahead=5)
        Appointment.objects.filter(id=second.id).update(status='completed')

        data = self.client.get('/api/intelligence/appointments/').data
        self.assertEqual(data['total'], 2)
        statuses = {row['name']: row['count'] for row in data['by_status']}
        self.assertEqual(statuses, {'pending': 1, 'completed': 1})

        cardiology = next(row for row in data['by_department']
                          if row['name'] == 'Cardiology')
        self.assertEqual(cardiology['doctors'], 1)
        self.assertEqual(cardiology['appointments'], 2)

    def test_revenue_report_splits_paid_from_outstanding(self):
        make_bill(self.patient, amount='400.00', paid=True, payment_method='card')
        make_bill(self.patient, amount='100.00', paid=False)

        data = self.client.get('/api/intelligence/revenue/').data
        self.assertEqual(Decimal(data['billed']), Decimal('500.00'))
        self.assertEqual(Decimal(data['collected']), Decimal('400.00'))
        self.assertEqual(Decimal(data['outstanding']), Decimal('100.00'))
        self.assertEqual(data['bills_total'], 2)
        self.assertEqual(data['bills_unpaid'], 1)
        methods = {row['payment_method'] for row in data['by_payment_method']}
        self.assertEqual(methods, {'card'})

    def test_doctor_utilization_counts_are_not_inflated_by_bills(self):
        """Counting appointments and summing bills in one query would fan out."""
        appointment = make_appointment(self.patient, self.doctor)
        Appointment.objects.filter(id=appointment.id).update(status='completed')
        Bill.objects.create(patient=self.patient, appointment=appointment,
                            amount='250.00', paid=True)

        row = self.client.get('/api/intelligence/doctors/').data[0]
        self.assertEqual(row['appointments_total'], 1)
        self.assertEqual(row['appointments_completed'], 1)
        self.assertEqual(row['completion_rate'], 1.0)
        self.assertEqual(Decimal(row['revenue_collected']), Decimal('250.00'))

    def test_doctor_with_no_appointments_reports_zero(self):
        row = self.client.get('/api/intelligence/doctors/').data[0]
        self.assertEqual(row['appointments_total'], 0)
        self.assertEqual(row['completion_rate'], 0.0)
        self.assertEqual(Decimal(row['revenue_collected']), Decimal('0.00'))

    def test_pharmacy_report_stock_and_prescribing(self):
        low = make_medicine('Aspirin', stock=3)
        make_medicine('Paracetamol', stock=500)
        make_medicine('Ibuprofen', stock=0)

        appointment = make_appointment(self.patient, self.doctor)
        prescription = make_prescription(appointment)
        PrescriptionMedicine.objects.create(
            prescription=prescription, medicine=low,
            dosage='1 tablet', duration='5 days')

        data = self.client.get('/api/intelligence/pharmacy/').data
        self.assertEqual(data['medicines_total'], 3)
        self.assertEqual(data['out_of_stock'], 1)
        names = {row['name'] for row in data['low_stock']}
        self.assertEqual(names, {'Aspirin', 'Ibuprofen'})
        self.assertEqual(data['most_prescribed'][0]['name'], 'Aspirin')
        self.assertEqual(data['most_prescribed'][0]['times_prescribed'], 1)

    def test_pharmacy_threshold_is_configurable(self):
        make_medicine('Aspirin', stock=3)
        make_medicine('Paracetamol', stock=50)
        data = self.client.get('/api/intelligence/pharmacy/?threshold=100').data
        self.assertEqual(len(data['low_stock']), 2)

    def test_window_parameter_is_clamped_and_survives_garbage(self):
        for value, expected in [('7', 7), ('0', 1), ('9999', 365), ('abc', 30)]:
            data = self.client.get(
                f'/api/intelligence/appointments/?days={value}').data
            self.assertEqual(data['window_days'], expected, value)


class ReportEfficiencyTests(APITestCase):
    """Reports span the whole hospital, so they must aggregate in SQL."""

    def setUp(self):
        self.admin = make_user('admin1', 'admin')
        department = make_department('Cardiology')
        patient = make_patient('patient1')
        for i in range(8):
            doctor = make_doctor(f'doctor{i}', department=department)
            appointment = make_appointment(patient, doctor, days_ahead=i + 1)
            Bill.objects.create(patient=patient, appointment=appointment,
                                amount='100.00', paid=True)
        self.client.force_authenticate(self.admin)

    def test_doctor_report_query_count_does_not_grow_with_doctors(self):
        with CaptureQueriesContext(connection) as ctx:
            response = self.client.get('/api/intelligence/doctors/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 8)
        # One query for the doctors, one for revenue, plus auth lookups.
        self.assertLess(len(ctx.captured_queries), 10)
