"""Prescriptions serializers."""

from django.db import transaction
from rest_framework import serializers

from .models import Medicine, Prescription, PrescriptionMedicine


class MedicineSerializer(serializers.ModelSerializer):
    in_stock = serializers.SerializerMethodField()

    class Meta:
        model = Medicine
        fields = ('id', 'name', 'description', 'unit', 'price',
                  'stock_quantity', 'in_stock', 'created_at', 'updated_at')
        read_only_fields = ('id', 'created_at', 'updated_at')

    def get_in_stock(self, obj) -> bool:
        return obj.stock_quantity > 0


class PrescriptionMedicineSerializer(serializers.ModelSerializer):
    """Read/standalone representation, including the parent prescription."""
    medicine_name = serializers.CharField(source='medicine.name', read_only=True)
    medicine_details = MedicineSerializer(source='medicine', read_only=True)

    class Meta:
        model = PrescriptionMedicine
        fields = ('id', 'prescription', 'medicine', 'medicine_name',
                  'medicine_details', 'dosage', 'duration', 'frequency',
                  'instructions', 'created_at')
        read_only_fields = ('id', 'created_at')


class PrescriptionMedicineWriteSerializer(serializers.ModelSerializer):
    """Nested writer. Deliberately omits `prescription`: the parent row does not
    exist yet when these are validated, and it is supplied on create()."""

    class Meta:
        model = PrescriptionMedicine
        fields = ('medicine', 'dosage', 'duration', 'frequency', 'instructions')


class PrescriptionSerializer(serializers.ModelSerializer):
    medicines = PrescriptionMedicineSerializer(many=True, read_only=True)
    patient_name = serializers.CharField(source='appointment.patient.user.get_full_name', read_only=True)
    doctor_name = serializers.CharField(source='appointment.doctor.user.get_full_name', read_only=True)

    class Meta:
        model = Prescription
        fields = ('id', 'appointment', 'patient_name', 'doctor_name',
                  'diagnosis', 'notes', 'medicines', 'created_at', 'updated_at')
        read_only_fields = ('id', 'created_at', 'updated_at')


class PrescriptionCreateSerializer(serializers.ModelSerializer):
    medicines = PrescriptionMedicineWriteSerializer(many=True, required=False)

    class Meta:
        model = Prescription
        fields = ('id', 'appointment', 'diagnosis', 'notes', 'medicines')

    def validate(self, attrs):
        # Check if prescription already exists for this appointment
        appointment = attrs.get('appointment')
        if Prescription.objects.filter(appointment=appointment).exists():
            raise serializers.ValidationError(
                "Prescription already exists for this appointment"
            )
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        medicines_data = validated_data.pop('medicines', [])
        prescription = Prescription.objects.create(**validated_data)

        PrescriptionMedicine.objects.bulk_create([
            PrescriptionMedicine(prescription=prescription, **medicine_data)
            for medicine_data in medicines_data
        ])

        return prescription

    def to_representation(self, instance):
        return PrescriptionSerializer(instance, context=self.context).data
