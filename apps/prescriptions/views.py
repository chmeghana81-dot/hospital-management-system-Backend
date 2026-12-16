"""Prescriptions API views."""

from django.db.models import Q
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from authentication.permissions import IsAdmin

from .models import Medicine, Prescription
from .permissions import CanWritePrescription, IsPrescribingDoctorOrAdmin
from .serializers import (
    MedicineSerializer, PrescriptionCreateSerializer, PrescriptionSerializer,
)


class PrescriptionViewSet(viewsets.ModelViewSet):
    queryset = Prescription.objects.all()
    permission_classes = [IsAuthenticated]

    def get_serializer_class(self):
        if self.action == 'create':
            return PrescriptionCreateSerializer
        return PrescriptionSerializer

    def get_permissions(self):
        if self.action == 'create':
            return [CanWritePrescription()]
        if self.action in ('update', 'partial_update', 'destroy'):
            return [CanWritePrescription(), IsPrescribingDoctorOrAdmin()]
        return [IsAuthenticated()]

    def perform_create(self, serializer):
        """A doctor may only prescribe against their own appointment. The
        object-level check cannot cover create -- there is no object yet -- so
        the appointment being written to is checked here."""
        user = self.request.user
        appointment = serializer.validated_data.get('appointment')
        if (user.role == 'doctor'
                and appointment is not None
                and appointment.doctor.user_id != user.id):
            raise PermissionDenied(
                "You can only write prescriptions for your own appointments."
            )
        serializer.save()

    def get_queryset(self):
        user = self.request.user
        base = (
            Prescription.objects
            .select_related('appointment__patient__user',
                            'appointment__doctor__user')
            .prefetch_related('medicines__medicine')
        )

        if user.role == 'admin':
            return base
        elif user.role == 'doctor':
            return base.filter(appointment__doctor__user=user)
        elif user.role == 'patient':
            return base.filter(appointment__patient__user=user)
        return Prescription.objects.none()


class MedicineViewSet(viewsets.ModelViewSet):
    queryset = Medicine.objects.all()
    serializer_class = MedicineSerializer
    permission_classes = [IsAuthenticated]

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsAdmin()]
        return [IsAuthenticated()]

    def get_queryset(self):
        qs = Medicine.objects.all()

        # `search` is handled here rather than only in the search/ action so
        # results stay paginated -- the action returns a plain list.
        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(name__icontains=search) | Q(description__icontains=search)
            )

        in_stock = self.request.query_params.get('in_stock')
        if in_stock is not None:
            if in_stock.lower() == 'true':
                qs = qs.filter(stock_quantity__gt=0)
            else:
                qs = qs.filter(stock_quantity=0)
        return qs

    @action(detail=False, methods=['get'])
    def search(self, request):
        query = request.query_params.get('q', '')
        if query:
            medicines = self.get_queryset().filter(
                Q(name__icontains=query) |
                Q(description__icontains=query)
            )
            serializer = self.get_serializer(medicines, many=True)
            return Response(serializer.data)
        return Response([])

    @action(detail=False, methods=['get'])
    def low_stock(self, request):
        """Medicines at or below a stock threshold (default 10)."""
        try:
            threshold = int(request.query_params.get('threshold', 10))
        except ValueError:
            return Response(
                {"threshold": "Must be a whole number."},
                status=400
            )
        medicines = Medicine.objects.filter(stock_quantity__lte=threshold)
        return Response(self.get_serializer(medicines, many=True).data)
