from datetime import time, timedelta
import random

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from appointments.models import Appointment
from billing.models import Bill
from departments.models import Department
from doctors.models import Doctor
from patients.models import Patient
from prescriptions.models import Medicine, Prescription, PrescriptionMedicine

User = get_user_model()

WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']


class Command(BaseCommand):
    help = 'Create test data for Hospital Management System'

    def handle(self, *args, **kwargs):
        self.stdout.write('Creating test data...')

        # Create departments
        departments = [
            'Cardiology', 'Neurology', 'Orthopedics', 'Pediatrics',
            'Dermatology', 'Ophthalmology', 'ENT', 'Gynecology',
            'Psychiatry', 'Radiology'
        ]
        for dept in departments:
            Department.objects.get_or_create(
                name=dept,
                defaults={'description': f'{dept} department'}
            )
            self.stdout.write(f'Created department: {dept}')

        # Create admin user
        admin, created = User.objects.get_or_create(
            username='admin',
            defaults={
                'email': 'admin@hospital.com',
                'first_name': 'Admin',
                'last_name': 'User',
                'role': 'admin',
                'phone': '+8801700000001',
                'address': 'Hospital HQ',
                'is_staff': True,
                'is_superuser': True
            }
        )
        if created:
            admin.set_password('admin123')
            admin.save()
            self.stdout.write('Created admin user')

        # Create receptionist
        receptionist, created = User.objects.get_or_create(
            username='receptionist',
            defaults={
                'email': 'receptionist@hospital.com',
                'first_name': 'Reception',
                'last_name': 'Staff',
                'role': 'receptionist',
                'phone': '+8801700000002',
                'address': 'Front Desk',
            }
        )
        if created:
            receptionist.set_password('receptionist123')
            receptionist.save()
            self.stdout.write('Created receptionist')

        # Create doctors
        doctor_data = [
            ('dr_john', 'John', 'Smith', 'Cardiology', 'Cardiologist', 15, True, 1500),
            ('dr_sarah', 'Sarah', 'Johnson', 'Neurology', 'Neurologist', 12, True, 1800),
            ('dr_michael', 'Michael', 'Brown', 'Orthopedics', 'Orthopedic Surgeon', 10, True, 1200),
            ('dr_emily', 'Emily', 'Davis', 'Pediatrics', 'Pediatrician', 8, True, 900),
            ('dr_david', 'David', 'Wilson', 'Dermatology', 'Dermatologist', 7, True, 1000),
            ('dr_lisa', 'Lisa', 'Anderson', 'Ophthalmology', 'Ophthalmologist', 9, True, 1100),
            ('dr_robert', 'Robert', 'Taylor', 'ENT', 'ENT Specialist', 11, True, 1300),
            ('dr_maria', 'Maria', 'Martinez', 'Gynecology', 'Gynecologist', 6, True, 1400),
        ]

        doctors = []
        for username, first, last, dept_name, spec, exp, available, fee in doctor_data:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    'email': f'{username}@hospital.com',
                    'first_name': first,
                    'last_name': last,
                    'role': 'doctor',
                    'phone': f'+88017{random.randint(10000000, 99999999)}',
                    'address': f'{dept_name} Wing',
                }
            )
            if created:
                user.set_password('doctor123')
                user.save()

            dept = Department.objects.get(name=dept_name)
            doctor, created = Doctor.objects.get_or_create(
                user=user,
                defaults={
                    'department': dept,
                    'specialization': spec,
                    'phone': f'+123456789{random.randint(10, 99)}',
                    'experience': exp,
                    'is_available': available,
                    'consultation_fee': fee,
                    'available_days': random.sample(WEEKDAYS, k=random.randint(2, 4)),
                    'available_time_start': time(9, 0),
                    'available_time_end': time(17, 0),
                }
            )
            doctors.append(doctor)
            self.stdout.write(f'Created doctor: Dr. {first} {last}')

        # Create patients
        patient_data = [
            ('alicew', 'Alice', 'Williams', 25, 'F', 'O+', '123 Main St', '+9876543210'),
            ('bobj', 'Bob', 'Jones', 45, 'M', 'A+', '456 Oak Ave', '+9876543211'),
            ('charlie_m', 'Charlie', 'Miller', 35, 'M', 'B+', '789 Pine St', '+9876543212'),
            ('diana_w', 'Diana', 'Wilson', 28, 'F', 'AB+', '321 Elm St', '+9876543213'),
            ('eve_b', 'Eve', 'Brown', 32, 'F', 'O-', '654 Maple Ave', '+9876543214'),
            ('frank_t', 'Frank', 'Taylor', 50, 'M', 'A-', '987 Cedar St', '+9876543215'),
            ('grace_l', 'Grace', 'Lee', 22, 'F', 'B-', '147 Birch St', '+9876543216'),
            ('henry_k', 'Henry', 'Kim', 40, 'M', 'AB-', '258 Oak St', '+9876543217'),
        ]
        histories = ['Hypertension since 2019', 'Type 2 diabetes', 'Asthma (childhood)',
                     'No significant history', 'Appendectomy 2015']
        allergy_list = ['Penicillin', 'Peanuts', 'Pollen', 'None known', 'Latex']

        patients = []
        for username, first, last, age, gender, blood, address, phone in patient_data:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    'email': f'{username}@email.com',
                    'first_name': first,
                    'last_name': last,
                    'role': 'patient',
                    'phone': phone,
                    'address': address,
                }
            )
            if created:
                user.set_password('patient123')
                user.save()

            patient, created = Patient.objects.get_or_create(
                user=user,
                defaults={
                    'age': age,
                    'gender': gender,
                    'blood_group': blood,
                    'address': address,
                    'phone': phone,
                    'medical_history': random.choice(histories),
                    'allergies': random.choice(allergy_list),
                }
            )
            patients.append(patient)
            self.stdout.write(f'Created patient: {first} {last}')

        # Create medicines
        medicine_data = [
            ('Paracetamol', 'Pain reliever and fever reducer', '500mg tablet', 2.50),
            ('Ibuprofen', 'Anti-inflammatory pain reliever', '400mg tablet', 3.00),
            ('Amoxicillin', 'Antibiotic for bacterial infections', '500mg capsule', 8.75),
            ('Ciprofloxacin', 'Antibiotic for various infections', '500mg tablet', 12.00),
            ('Aspirin', 'Blood thinner and pain reliever', '81mg tablet', 1.80),
            ('Metformin', 'Antidiabetic medication', '850mg tablet', 5.40),
            ('Losartan', 'Blood pressure medication', '50mg tablet', 6.20),
            ('Omeprazole', 'Proton pump inhibitor', '20mg capsule', 7.10),
            ('Atorvastatin', 'Cholesterol-lowering medication', '20mg tablet', 9.30),
            ('Levothyroxine', 'Thyroid hormone replacement', '100mcg tablet', 4.60),
            ('Amlodipine', 'Blood pressure medication', '10mg tablet', 5.90),
            ('Metoprolol', 'Beta blocker for heart conditions', '50mg tablet', 6.75),
        ]

        medicines = []
        for name, desc, unit, price in medicine_data:
            medicine, created = Medicine.objects.get_or_create(
                name=name,
                defaults={
                    'description': desc,
                    'unit': unit,
                    'price': price,
                    'stock_quantity': random.randint(0, 400),
                }
            )
            medicines.append(medicine)
            self.stdout.write(f'Created medicine: {name}')

        reasons = ['Routine check-up', 'Follow-up visit', 'Persistent headache',
                   'Chest discomfort', 'Skin rash', 'Annual screening']
        frequencies = ['Once daily', 'Twice daily', 'Three times daily', 'Every 8 hours']
        instruction_list = ['Take after meals', 'Take on an empty stomach',
                            'Avoid alcohol', 'Complete the full course']
        payment_methods = ['cash', 'card', 'mobile_banking', 'insurance']

        # Create appointments
        for i in range(20):
            patient = random.choice(patients)
            doctor = random.choice(doctors)
            date = timezone.now() + timedelta(days=random.randint(1, 30))
            status = random.choice(['pending', 'approved', 'completed', 'cancelled'])

            appointment = Appointment.objects.create(
                patient=patient,
                doctor=doctor,
                appointment_date=date,
                status=status,
                reason=random.choice(reasons),
            )
            self.stdout.write(f'Created appointment {i+1}')

            # Create prescription for approved or completed appointments
            if status in ['approved', 'completed'] and random.choice([True, False]):
                prescription = Prescription.objects.create(
                    appointment=appointment,
                    diagnosis=f'Diagnosis for patient {patient.user.username}',
                    notes=f'Treatment notes for appointment {appointment.id}'
                )

                # Add medicines to prescription
                for _ in range(random.randint(1, 4)):
                    medicine = random.choice(medicines)
                    PrescriptionMedicine.objects.create(
                        prescription=prescription,
                        medicine=medicine,
                        dosage=f"{random.randint(1, 3)} {medicine.unit}",
                        duration=f"{random.randint(3, 14)} days",
                        frequency=random.choice(frequencies),
                        instructions=random.choice(instruction_list),
                    )
                self.stdout.write(f'Created prescription for appointment {appointment.id}')

            # Create bill for some appointments
            if status == 'completed' and random.choice([True, False]):
                is_paid = random.choice([True, False])
                Bill.objects.create(
                    patient=patient,
                    appointment=appointment,
                    amount=round(random.uniform(50, 500), 2),
                    paid=is_paid,
                    payment_method=random.choice(payment_methods) if is_paid else '',
                    payment_date=timezone.now() if is_paid else None,
                    # invoice_number is allocated by Bill.save()
                )
                self.stdout.write(f'Created bill for appointment {appointment.id}')

        self.stdout.write(self.style.SUCCESS('Test data created successfully!'))
