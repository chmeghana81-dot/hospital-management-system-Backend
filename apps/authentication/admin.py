"""Authentication admin registrations."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


class CustomUserAdmin(UserAdmin):
    list_display = ('username', 'email', 'first_name', 'last_name', 'role',
                    'phone', 'is_active')
    list_filter = ('role', 'is_active')
    fieldsets = UserAdmin.fieldsets + (
        ('Additional Info', {
            'fields': ('role', 'phone', 'address', 'profile_picture'),
        }),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Additional Info', {
            'fields': ('role', 'phone', 'address', 'profile_picture'),
        }),
    )
    search_fields = ('username', 'email', 'first_name', 'last_name', 'phone')
    # UserAdmin's inherited "Important dates" fieldset lists date_joined, but
    # this model redefines it as auto_now_add, which makes it non-editable --
    # and a non-editable field in a fieldset is a hard FieldError. Marking it
    # read-only keeps it on the page (Django drops read-only fields from the
    # form) instead of dropping it from the fieldset. last_login joins it:
    # both are maintained by Django, not by whoever is editing the record.
    readonly_fields = ('date_joined', 'last_login')


admin.site.register(User, CustomUserAdmin)
