"""Billing admin registrations."""

from django.contrib import admin

from .models import Bill


@admin.register(Bill)
class BillAdmin(admin.ModelAdmin):
    list_display = ('id', 'invoice_number', 'patient', 'amount', 'paid',
                    'payment_method', 'payment_date')
    list_filter = ('paid', 'payment_method', 'created_at')
    search_fields = ('patient__user__username', 'invoice_number')
    readonly_fields = ('created_at', 'updated_at')
    fieldsets = (
        (None, {'fields': ('invoice_number', 'patient', 'appointment', 'amount')}),
        ('Payment', {'fields': ('paid', 'payment_method', 'payment_date')}),
        ('Timestamps', {'fields': ('created_at', 'updated_at')}),
    )
