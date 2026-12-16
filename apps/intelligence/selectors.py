from django.db.models import Count, Sum, Avg, Q
from django.utils import timezone
from datetime import timedelta
from appointments.models import Appointment
from billing.models import Bill
from doctors.models import Doctor
from patients.models import Patient

class RevenueSelectors:
    @staticmethod
    def get_total_revenue():
        """Get total revenue from all paid bills"""
        return Bill.objects.filter(paid=True).aggregate(total=Sum('amount'))['total'] or 0
    
    @staticmethod
    def get_revenue_by_period(days=30):
        """Get revenue for a specific period"""
        start_date = timezone.now() - timedelta(days=days)
        return Bill.objects.filter(
            paid=True,
            payment_date__gte=start_date
        ).aggregate(total=Sum('amount'))['total'] or 0
    
    @staticmethod
    def get_monthly_revenue():
        """Get monthly revenue for current year"""
        current_year = timezone.now().year
        return Bill.objects.filter(
            paid=True,
            payment_date__year=current_year
        ).values('payment_date__month').annotate(
            total=Sum('amount')
        ).order_by('payment_date__month')

class AppointmentSelectors:
    @staticmethod
    def get_appointment_stats():
        """Get appointment statistics"""
        total = Appointment.objects.count()
        pending = Appointment.objects.filter(status='pending').count()
        approved = Appointment.objects.filter(status='approved').count()
        completed = Appointment.objects.filter(status='completed').count()
        cancelled = Appointment.objects.filter(status='cancelled').count()
        
        return {
            'total': total,
            'pending': pending,
            'approved': approved,
            'completed': completed,
            'cancelled': cancelled,
            'completion_rate': round((completed / total * 100) if total > 0 else 0, 2)
        }
    
    @staticmethod
    def get_doctor_workload(doctor_id=None):
        """Get doctor workload statistics"""
        query = Appointment.objects.filter(
            status__in=['pending', 'approved']
        )
        if doctor_id:
            query = query.filter(doctor_id=doctor_id)
        
        return query.values('doctor__user__first_name', 'doctor__user__last_name').annotate(
            pending_appointments=Count('id', filter=Q(status='pending')),
            approved_appointments=Count('id', filter=Q(status='approved'))
        )

class DoctorSelectors:
    @staticmethod
    def get_doctor_availability_ratio():
        """Get ratio of available vs total doctors"""
        total = Doctor.objects.count()
        available = Doctor.objects.filter(is_available=True).count()
        return {
            'total_doctors': total,
            'available_doctors': available,
            'availability_ratio': round((available / total * 100) if total > 0 else 0, 2)
        }

class PatientSelectors:
    @staticmethod
    def get_patient_statistics():
        """Get patient statistics"""
        total = Patient.objects.count()
        by_gender = Patient.objects.values('gender').annotate(count=Count('id'))
        by_blood_group = Patient.objects.values('blood_group').annotate(count=Count('id'))
        
        return {
            'total_patients': total,
            'gender_distribution': by_gender,
            'blood_group_distribution': by_blood_group
        }