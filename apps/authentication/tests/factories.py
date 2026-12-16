"""Shared object builders for the domain test suites.

Kept in authentication because every other domain hangs off User.
"""

from datetime import time, timedelta

from django.utils import timezone

from appointments.models import Appointment
from authentication.models import User
from billing.models import Bill
from departments.models import Department
from doctors.models import Doctor
from patients.models import Patient
from prescriptions.models import Medicine, Prescription

PASSWORD = 'Sup3rSecret!pw'


def make_user(username, role, **extra):
    return User.objects.create_user(
        username=username,
        email=f'{username}@example.com',
        password=PASSWORD,
        first_name=username.title(),
        last_name='Test',
        role=role,
        **extra,
    )


def make_patient(username='patient1', **extra):
    user = make_user(username, 'patient')
    return Patient.objects.create(
        user=user, age=30, gender='M', blood_group='O+',
        address='1 Test Street', phone='+880170000000',
        medical_history='', allergies='', **extra,
    )


def make_department(name='Cardiology'):
    return Department.objects.create(name=name, description=f'{name} department')


def make_doctor(username='doctor1', department=None, **extra):
    user = make_user(username, 'doctor')
    return Doctor.objects.create(
        user=user,
        department=department or make_department(f'Dept-{username}'),
        specialization='Cardiologist',
        phone='+880170000001',
        experience=5,
        consultation_fee='1500.00',
        available_days=['Monday', 'Wednesday'],
        available_time_start=time(9, 0),
        available_time_end=time(17, 0),
        **extra,
    )


def make_appointment(patient, doctor, days_ahead=1, **extra):
    return Appointment.objects.create(
        patient=patient,
        doctor=doctor,
        appointment_date=timezone.now() + timedelta(days=days_ahead),
        reason='Routine check-up',
        **extra,
    )


def make_medicine(name='Paracetamol', stock=100):
    return Medicine.objects.create(
        name=name, description='Pain reliever', unit='500mg tablet',
        price='2.50', stock_quantity=stock,
    )


def make_prescription(appointment, **extra):
    return Prescription.objects.create(
        appointment=appointment, diagnosis='Flu', notes='', **extra,
    )


def make_bill(patient, amount='250.00', **extra):
    """invoice_number is left to Bill.save() unless a caller passes one."""
    return Bill.objects.create(patient=patient, amount=amount, **extra)
