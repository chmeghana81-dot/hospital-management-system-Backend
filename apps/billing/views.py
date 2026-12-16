"""Billing API views."""

from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from authentication.permissions import IsAdminOrReceptionist

from .models import Bill
from .permissions import CanSettleBill
from .serializers import BillSerializer


class BillViewSet(viewsets.ModelViewSet):
    queryset = Bill.objects.all()
    serializer_class = BillSerializer
    permission_classes = [IsAuthenticated]

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsAdminOrReceptionist()]
        if self.action in ['mark_paid', 'mark_unpaid']:
            return [CanSettleBill()]
        return [IsAuthenticated()]

    def get_queryset(self):
        user = self.request.user
        base = Bill.objects.select_related('patient__user')

        if user.role in ['admin', 'receptionist']:
            qs = base
        elif user.role == 'patient':
            qs = base.filter(patient__user=user)
        else:
            return Bill.objects.none()

        patient_id = self.request.query_params.get('patient_id')
        appointment_id = self.request.query_params.get('appointment_id')
        paid = self.request.query_params.get('paid')
        invoice_number = self.request.query_params.get('invoice_number')
        payment_method = self.request.query_params.get('payment_method')

        if patient_id:
            qs = qs.filter(patient_id=patient_id)
        if appointment_id:
            qs = qs.filter(appointment_id=appointment_id)
        if paid is not None:
            qs = qs.filter(paid=paid.lower() == 'true')
        if invoice_number:
            qs = qs.filter(invoice_number__icontains=invoice_number)
        if payment_method:
            qs = qs.filter(payment_method__iexact=payment_method)

        return qs

    @action(detail=True, methods=['post'])
    def mark_paid(self, request, pk=None):
        bill = self.get_object()
        if bill.paid:
            return Response(
                {"error": "Bill is already paid"},
                status=status.HTTP_400_BAD_REQUEST
            )
        bill.paid = True
        bill.payment_method = request.data.get('payment_method', bill.payment_method)
        bill.payment_date = timezone.now()
        bill.save(update_fields=['paid', 'payment_method', 'payment_date', 'updated_at'])
        return Response(self.get_serializer(bill).data)

    @action(detail=True, methods=['post'])
    def mark_unpaid(self, request, pk=None):
        bill = self.get_object()
        if not bill.paid:
            return Response(
                {"error": "Bill is not paid yet"},
                status=status.HTTP_400_BAD_REQUEST
            )
        bill.paid = False
        bill.payment_method = ''
        bill.payment_date = None
        bill.save(update_fields=['paid', 'payment_method', 'payment_date', 'updated_at'])
        return Response(self.get_serializer(bill).data)
