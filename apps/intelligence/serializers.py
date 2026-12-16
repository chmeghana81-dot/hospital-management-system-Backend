"""Intelligence serializers.

These shape report responses and give drf-spectacular a real schema to publish
-- they are not backed by models, since this domain owns no tables.
"""

from rest_framework import serializers


class OverviewSerializer(serializers.Serializer):
    patients = serializers.IntegerField()
    doctors = serializers.IntegerField()
    doctors_available = serializers.IntegerField()
    departments = serializers.IntegerField()
    appointments_today = serializers.IntegerField()
    appointments_upcoming = serializers.IntegerField()
    appointments_pending = serializers.IntegerField()
    revenue_collected = serializers.DecimalField(max_digits=14, decimal_places=2)
    revenue_outstanding = serializers.DecimalField(max_digits=14, decimal_places=2)
    medicines_low_stock = serializers.IntegerField()


class NamedCountSerializer(serializers.Serializer):
    name = serializers.CharField()
    count = serializers.IntegerField()


class DepartmentVolumeSerializer(serializers.Serializer):
    department_id = serializers.IntegerField()
    name = serializers.CharField()
    doctors = serializers.IntegerField()
    appointments = serializers.IntegerField()


class DailyVolumeSerializer(serializers.Serializer):
    date = serializers.DateField()
    count = serializers.IntegerField()


class AppointmentReportSerializer(serializers.Serializer):
    window_days = serializers.IntegerField()
    total = serializers.IntegerField()
    by_status = NamedCountSerializer(many=True)
    by_department = DepartmentVolumeSerializer(many=True)
    daily = DailyVolumeSerializer(many=True)


class MonthlyRevenueSerializer(serializers.Serializer):
    month = serializers.DateField()
    billed = serializers.DecimalField(max_digits=14, decimal_places=2)
    collected = serializers.DecimalField(max_digits=14, decimal_places=2)


class PaymentMethodSerializer(serializers.Serializer):
    payment_method = serializers.CharField()
    count = serializers.IntegerField()
    total = serializers.DecimalField(max_digits=14, decimal_places=2)


class RevenueReportSerializer(serializers.Serializer):
    window_days = serializers.IntegerField()
    billed = serializers.DecimalField(max_digits=14, decimal_places=2)
    collected = serializers.DecimalField(max_digits=14, decimal_places=2)
    outstanding = serializers.DecimalField(max_digits=14, decimal_places=2)
    bills_total = serializers.IntegerField()
    bills_unpaid = serializers.IntegerField()
    by_payment_method = PaymentMethodSerializer(many=True)
    monthly = MonthlyRevenueSerializer(many=True)


class DoctorUtilizationSerializer(serializers.Serializer):
    doctor_id = serializers.IntegerField()
    name = serializers.CharField()
    department = serializers.CharField(allow_null=True)
    is_available = serializers.BooleanField()
    appointments_total = serializers.IntegerField()
    appointments_completed = serializers.IntegerField()
    appointments_cancelled = serializers.IntegerField()
    completion_rate = serializers.FloatField()
    revenue_collected = serializers.DecimalField(max_digits=14, decimal_places=2)


class MedicineStockSerializer(serializers.Serializer):
    medicine_id = serializers.IntegerField()
    name = serializers.CharField()
    stock_quantity = serializers.IntegerField()
    price = serializers.DecimalField(max_digits=10, decimal_places=2)


class TopMedicineSerializer(serializers.Serializer):
    medicine_id = serializers.IntegerField()
    name = serializers.CharField()
    times_prescribed = serializers.IntegerField()


class PharmacyReportSerializer(serializers.Serializer):
    threshold = serializers.IntegerField()
    medicines_total = serializers.IntegerField()
    out_of_stock = serializers.IntegerField()
    stock_value = serializers.DecimalField(max_digits=14, decimal_places=2)
    low_stock = MedicineStockSerializer(many=True)
    most_prescribed = TopMedicineSerializer(many=True)
