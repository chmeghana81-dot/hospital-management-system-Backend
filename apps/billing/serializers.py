"""Billing serializers."""

from rest_framework import serializers

from .models import Bill


class BillSerializer(serializers.ModelSerializer):
    patient_name = serializers.CharField(source='patient.user.get_full_name', read_only=True)

    class Meta:
        model = Bill
        fields = ('id', 'patient', 'patient_name', 'appointment', 'amount',
                  'paid', 'payment_method', 'payment_date', 'invoice_number',
                  'created_at', 'updated_at')
        read_only_fields = ('id', 'created_at', 'updated_at')
        extra_kwargs = {
            # Bill.appointment is nullable, so it is optional on write.
            'appointment': {'required': False, 'allow_null': True},
            # Allocated by Bill.save() when omitted; supplying one (an imported
            # invoice, say) still works.
            'invoice_number': {'required': False},
        }

    def validate_amount(self, value):
        if value < 0:
            raise serializers.ValidationError("Bill amount cannot be negative.")
        return value

    def validate(self, attrs):
        paid = attrs.get('paid', getattr(self.instance, 'paid', False))
        payment_date = attrs.get('payment_date',
                                 getattr(self.instance, 'payment_date', None))
        if payment_date and not paid:
            raise serializers.ValidationError(
                {"payment_date": "An unpaid bill cannot carry a payment date."}
            )
        return attrs
