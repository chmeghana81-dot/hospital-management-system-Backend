from decimal import Decimal
from django.db.models import Sum
from billing.models import Bill
from doctors.models import Doctor

class FinancialCalculations:
    @staticmethod
    def calculate_collection_efficiency():
        """Calculate collection efficiency (paid vs total bills)"""
        total_bills = Bill.objects.aggregate(total=Sum('amount'))['total'] or 0
        paid_bills = Bill.objects.filter(paid=True).aggregate(total=Sum('amount'))['total'] or 0
        
        efficiency = (paid_bills / total_bills * 100) if total_bills > 0 else 0
        return {
            'total_amount': total_bills,
            'collected_amount': paid_bills,
            'outstanding_amount': total_bills - paid_bills,
            'efficiency_ratio': round(efficiency, 2)
        }
    
    @staticmethod
    def calculate_avg_consultation_fee():
        """Calculate average consultation fee across all doctors"""
        avg_fee = Doctor.objects.aggregate(avg=Sum('consultation_fee') / Count('id')) if Doctor.objects.exists() else 0
        return avg_fee

class AvailabilityCalculations:
    @staticmethod
    def calculate_doctor_availability():
        """Calculate doctor availability metrics"""
        total = Doctor.objects.count()
        available = Doctor.objects.filter(is_available=True).count()
        
        return {
            'total': total,
            'available': available,
            'unavailable': total - available,
            'availability_percentage': round((available / total * 100) if total > 0 else 0, 2)
        }