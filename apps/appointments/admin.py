"""Appointments admin registrations."""

from django.contrib import admin

from .models import Appointment


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ('id', 'patient', 'doctor', 'appointment_date', 'status')
    list_filter = ('status', 'appointment_date')
    search_fields = ('patient__user__username', 'doctor__user__username', 'reason')
    readonly_fields = ('created_at', 'updated_at')
    date_hierarchy = 'appointment_date'
    fieldsets = (
        (None, {'fields': ('patient', 'doctor', 'appointment_date', 'status')}),
        ('Detail', {'fields': ('reason', 'notes')}),
        ('Timestamps', {'fields': ('created_at', 'updated_at')}),
    )
