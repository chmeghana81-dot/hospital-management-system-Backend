"""Prescriptions admin registrations."""

from django.contrib import admin

from .models import Medicine, Prescription, PrescriptionMedicine


class PrescriptionMedicineInline(admin.TabularInline):
    model = PrescriptionMedicine
    extra = 1
    readonly_fields = ('created_at',)


@admin.register(Prescription)
class PrescriptionAdmin(admin.ModelAdmin):
    list_display = ('id', 'appointment', 'created_at', 'updated_at')
    search_fields = ('appointment__patient__user__username', 'diagnosis')
    readonly_fields = ('created_at', 'updated_at')
    inlines = [PrescriptionMedicineInline]


@admin.register(Medicine)
class MedicineAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'unit', 'price', 'stock_quantity')
    list_filter = ('unit',)
    search_fields = ('name', 'description')
    readonly_fields = ('created_at', 'updated_at')


@admin.register(PrescriptionMedicine)
class PrescriptionMedicineAdmin(admin.ModelAdmin):
    list_display = ('id', 'prescription', 'medicine', 'dosage', 'duration', 'frequency')
    search_fields = ('medicine__name',)
    readonly_fields = ('created_at',)
