"""Intelligence API views.

Read-only reporting across the other domains. Every figure is produced by
database aggregation rather than by walking querysets in Python -- these
endpoints span the whole hospital, so a per-row loop would be the worst place
in the codebase for an N+1.
"""

from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, DateField, DecimalField, F, Q, Sum, Value
from django.db.models.functions import Coalesce, TruncDate, TruncMonth
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from appointments.models import ACTIVE_STATUSES, Appointment
from billing.models import Bill
from departments.models import Department
from doctors.models import Doctor
from patients.models import Patient
from prescriptions.models import Medicine

from .permissions import CanViewReports
from .serializers import (
    AppointmentReportSerializer, DoctorUtilizationSerializer,
    OverviewSerializer, PharmacyReportSerializer, RevenueReportSerializer,
)

DEFAULT_WINDOW_DAYS = 30
MAX_WINDOW_DAYS = 365
DEFAULT_LOW_STOCK_THRESHOLD = 10

DAYS_PARAM = OpenApiParameter(
    name='days', type=int, location=OpenApiParameter.QUERY,
    description=f'Reporting window in days (1-{MAX_WINDOW_DAYS}, '
                f'default {DEFAULT_WINDOW_DAYS}).',
)
THRESHOLD_PARAM = OpenApiParameter(
    name='threshold', type=int, location=OpenApiParameter.QUERY,
    description='Stock level at or below which a medicine counts as low '
                f'(default {DEFAULT_LOW_STOCK_THRESHOLD}).',
)


def money_field():
    """A fresh field instance per expression -- Django expressions take
    ownership of the output_field they are given."""
    return DecimalField(max_digits=14, decimal_places=2)


def money(expression):
    """Sum that reports 0.00 rather than None when nothing matches."""
    return Coalesce(expression, Value(Decimal('0.00')),
                    output_field=money_field())


class ReportViewSet(viewsets.ViewSet):
    """Aggregate reporting. All routes are read-only and staff-only."""

    permission_classes = [CanViewReports]

    # -- helpers ---------------------------------------------------------

    def _window_days(self, request):
        raw = request.query_params.get('days', DEFAULT_WINDOW_DAYS)
        try:
            days = int(raw)
        except (TypeError, ValueError):
            days = DEFAULT_WINDOW_DAYS
        return max(1, min(days, MAX_WINDOW_DAYS))

    # -- routes ----------------------------------------------------------

    @extend_schema(responses=OverviewSerializer)
    @action(detail=False, methods=['get'])
    def overview(self, request):
        """Headline numbers for a dashboard."""
        now = timezone.now()
        today = timezone.localdate()

        bills = Bill.objects.aggregate(
            collected=money(Sum('amount', filter=Q(paid=True))),
            outstanding=money(Sum('amount', filter=Q(paid=False))),
        )
        appointments = Appointment.objects.aggregate(
            today=Count('id', filter=Q(appointment_date__date=today)),
            upcoming=Count('id', filter=Q(appointment_date__gte=now,
                                          status__in=ACTIVE_STATUSES)),
            pending=Count('id', filter=Q(status='pending')),
        )
        doctors = Doctor.objects.aggregate(
            total=Count('id'),
            available=Count('id', filter=Q(is_available=True)),
        )

        data = {
            'patients': Patient.objects.count(),
            'doctors': doctors['total'],
            'doctors_available': doctors['available'],
            'departments': Department.objects.count(),
            'appointments_today': appointments['today'],
            'appointments_upcoming': appointments['upcoming'],
            'appointments_pending': appointments['pending'],
            'revenue_collected': bills['collected'],
            'revenue_outstanding': bills['outstanding'],
            'medicines_low_stock': Medicine.objects.filter(
                stock_quantity__lte=DEFAULT_LOW_STOCK_THRESHOLD).count(),
        }
        return Response(OverviewSerializer(data).data)

    @extend_schema(parameters=[DAYS_PARAM], responses=AppointmentReportSerializer)
    @action(detail=False, methods=['get'])
    def appointments(self, request):
        """Appointment volume by status, department, and day."""
        days = self._window_days(request)
        since = timezone.now() - timedelta(days=days)
        in_window = Appointment.objects.filter(created_at__gte=since)

        by_status = [
            {'name': row['status'], 'count': row['count']}
            for row in in_window.values('status')
                                .annotate(count=Count('id'))
                                .order_by('-count')
        ]

        by_department = [
            {
                'department_id': row['id'],
                'name': row['name'],
                'doctors': row['doctor_count'],
                'appointments': row['appointment_count'],
            }
            for row in Department.objects.annotate(
                doctor_count=Count('doctors', distinct=True),
                appointment_count=Count(
                    'doctors__appointments',
                    filter=Q(doctors__appointments__created_at__gte=since),
                    distinct=True,
                ),
            ).values('id', 'name', 'doctor_count', 'appointment_count')
             .order_by('-appointment_count', 'name')
        ]

        daily = [
            {'date': row['day'], 'count': row['count']}
            for row in in_window.annotate(day=TruncDate('created_at'))
                                .values('day')
                                .annotate(count=Count('id'))
                                .order_by('day')
        ]

        data = {
            'window_days': days,
            'total': in_window.count(),
            'by_status': by_status,
            'by_department': by_department,
            'daily': daily,
        }
        return Response(AppointmentReportSerializer(data).data)

    @extend_schema(parameters=[DAYS_PARAM], responses=RevenueReportSerializer)
    @action(detail=False, methods=['get'])
    def revenue(self, request):
        """Billed, collected, and outstanding money."""
        days = self._window_days(request)
        since = timezone.now() - timedelta(days=days)
        in_window = Bill.objects.filter(created_at__gte=since)

        totals = in_window.aggregate(
            billed=money(Sum('amount')),
            collected=money(Sum('amount', filter=Q(paid=True))),
            outstanding=money(Sum('amount', filter=Q(paid=False))),
            bills_total=Count('id'),
            bills_unpaid=Count('id', filter=Q(paid=False)),
        )

        by_payment_method = [
            {
                'payment_method': row['payment_method'] or 'unrecorded',
                'count': row['count'],
                'total': row['total'],
            }
            for row in in_window.filter(paid=True)
                                .values('payment_method')
                                .annotate(count=Count('id'), total=money(Sum('amount')))
                                .order_by('-total')
        ]

        monthly = [
            {
                'month': row['month'],
                'billed': row['billed'],
                'collected': row['collected'],
            }
            # created_at is a datetime; truncating to a DateField keeps the
            # month as a plain date rather than a tz-bearing datetime.
            for row in in_window.annotate(
                month=TruncMonth('created_at', output_field=DateField()))
                                .values('month')
                                .annotate(
                                    billed=money(Sum('amount')),
                                    collected=money(
                                        Sum('amount', filter=Q(paid=True))),
                                )
                                .order_by('month')
        ]

        data = {'window_days': days, 'by_payment_method': by_payment_method,
                'monthly': monthly, **totals}
        return Response(RevenueReportSerializer(data).data)

    @extend_schema(parameters=[DAYS_PARAM],
                   responses=DoctorUtilizationSerializer(many=True))
    @action(detail=False, methods=['get'])
    def doctors(self, request):
        """Per-doctor workload and the revenue their appointments collected."""
        days = self._window_days(request)
        since = timezone.now() - timedelta(days=days)

        rows = (
            Doctor.objects
            .select_related('user', 'department')
            .annotate(
                total=Count('appointments',
                            filter=Q(appointments__created_at__gte=since)),
                completed=Count('appointments',
                                filter=Q(appointments__created_at__gte=since,
                                         appointments__status='completed')),
                cancelled=Count('appointments',
                                filter=Q(appointments__created_at__gte=since,
                                         appointments__status='cancelled')),
            )
            .order_by('-total', 'user__first_name')
        )

        # Revenue is a separate query: joining bills alongside the appointment
        # counts above would fan the rows out and inflate every count.
        revenue_by_doctor = {
            row['appointment__doctor']: row['collected']
            for row in Bill.objects
            .filter(paid=True, appointment__isnull=False,
                    created_at__gte=since)
            .values('appointment__doctor')
            .annotate(collected=money(Sum('amount')))
        }

        report = []
        for doctor in rows:
            report.append({
                'doctor_id': doctor.id,
                'name': doctor.user.get_full_name(),
                'department': doctor.department.name if doctor.department else None,
                'is_available': doctor.is_available,
                'appointments_total': doctor.total,
                'appointments_completed': doctor.completed,
                'appointments_cancelled': doctor.cancelled,
                'completion_rate': (
                    round(doctor.completed / doctor.total, 3) if doctor.total else 0.0
                ),
                'revenue_collected': revenue_by_doctor.get(
                    doctor.id, Decimal('0.00')),
            })
        return Response(DoctorUtilizationSerializer(report, many=True).data)

    @extend_schema(parameters=[THRESHOLD_PARAM], responses=PharmacyReportSerializer)
    @action(detail=False, methods=['get'])
    def pharmacy(self, request):
        """Stock health and prescribing patterns."""
        try:
            threshold = int(request.query_params.get(
                'threshold', DEFAULT_LOW_STOCK_THRESHOLD))
        except (TypeError, ValueError):
            threshold = DEFAULT_LOW_STOCK_THRESHOLD
        threshold = max(0, threshold)

        stock = Medicine.objects.aggregate(
            total=Count('id'),
            out_of_stock=Count('id', filter=Q(stock_quantity=0)),
            value=money(Sum(F('price') * F('stock_quantity'),
                            output_field=money_field())),
        )

        low_stock = [
            {
                'medicine_id': m.id, 'name': m.name,
                'stock_quantity': m.stock_quantity, 'price': m.price,
            }
            for m in Medicine.objects.filter(stock_quantity__lte=threshold)
                                     .order_by('stock_quantity', 'name')
        ]

        most_prescribed = [
            {
                'medicine_id': row['id'],
                'name': row['name'],
                'times_prescribed': row['times_prescribed'],
            }
            for row in Medicine.objects
            .annotate(times_prescribed=Count('prescriptions'))
            .filter(times_prescribed__gt=0)
            .values('id', 'name', 'times_prescribed')
            .order_by('-times_prescribed', 'name')[:10]
        ]

        data = {
            'threshold': threshold,
            'medicines_total': stock['total'],
            'out_of_stock': stock['out_of_stock'],
            'stock_value': stock['value'],
            'low_stock': low_stock,
            'most_prescribed': most_prescribed,
        }
        return Response(PharmacyReportSerializer(data).data)
