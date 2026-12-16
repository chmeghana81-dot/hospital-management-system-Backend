"""Doctors admin registrations."""

from django.contrib import admin

from .models import Doctor


@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'department', 'specialization',
                    'consultation_fee', 'is_available')
    list_filter = ('department', 'is_available', 'specialization')
    search_fields = ('user__username', 'user__first_name', 'user__last_name')
    readonly_fields = ('created_at', 'updated_at')
    fieldsets = (
        (None, {'fields': ('user', 'department', 'specialization', 'phone',
                           'experience')}),
        ('Availability', {'fields': ('is_available', 'available_days',
                                     'available_time_start', 'available_time_end')}),
        ('Billing', {'fields': ('consultation_fee',)}),
        ('Timestamps', {'fields': ('created_at', 'updated_at')}),
    )
