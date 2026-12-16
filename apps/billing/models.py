from django.core.validators import MinValueValidator
from django.db import IntegrityError, models, transaction
from django.utils import timezone

from patients.models import Patient

INVOICE_PREFIX = 'INV'
INVOICE_SEQUENCE_WIDTH = 5
INVOICE_ALLOCATION_ATTEMPTS = 5


class Bill(models.Model):
    patient = models.ForeignKey(
        Patient,
        on_delete=models.CASCADE,
        related_name='bills'
    )
    appointment = models.OneToOneField(
        'appointments.Appointment',
        on_delete=models.SET_NULL,
        null=True,
        related_name='bill'
    )
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0)]
    )
    paid = models.BooleanField(default=False)
    payment_method = models.CharField(max_length=50, blank=True)
    payment_date = models.DateTimeField(null=True, blank=True)
    # Left blank on create and allocated in save(); callers may still supply
    # their own number (an imported invoice, say) and it will be respected.
    invoice_number = models.CharField(max_length=50, unique=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f"Bill #{self.invoice_number} - {self.patient}"

    def _next_invoice_number(self):
        """Next number in this year's series, e.g. INV-2026-00007."""
        prefix = f'{INVOICE_PREFIX}-{timezone.now().year}-'
        latest = (
            Bill.objects
            .filter(invoice_number__startswith=prefix)
            .order_by('-invoice_number')
            .values_list('invoice_number', flat=True)
            .first()
        )
        if latest:
            try:
                sequence = int(latest.rsplit('-', 1)[1]) + 1
            except (IndexError, ValueError):
                sequence = Bill.objects.filter(
                    invoice_number__startswith=prefix).count() + 1
        else:
            sequence = 1
        return f'{prefix}{sequence:0{INVOICE_SEQUENCE_WIDTH}d}'

    def save(self, *args, **kwargs):
        if self.invoice_number:
            return super().save(*args, **kwargs)

        # Two concurrent creates can pick the same number; the unique index
        # rejects the loser, so retry rather than surfacing a 500.
        for _ in range(INVOICE_ALLOCATION_ATTEMPTS):
            self.invoice_number = self._next_invoice_number()
            try:
                with transaction.atomic():
                    return super().save(*args, **kwargs)
            except IntegrityError:
                self.invoice_number = ''
        raise IntegrityError(
            "Could not allocate a unique invoice number after "
            f"{INVOICE_ALLOCATION_ATTEMPTS} attempts."
        )
