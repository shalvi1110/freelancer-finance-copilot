from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from django.db.models import Sum, Count
from django.db.models.functions import TruncMonth

from invoices.models import Invoice
from expenses.models import Expense
from .models import Forecast, Alert
from .serializers import ForecastSerializer, AlertSerializer
from .tasks import generate_forecast_for_user


# ─── Dashboard ───────────────────────────────────────────────────────────────

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def dashboard_summary(request):
    """High-level numbers for the dashboard cards."""
    user = request.user

    # Use Python-level aggregation for computed properties
    invoices = Invoice.objects.filter(user=user).prefetch_related('items', 'payments')
    total_billed = sum(inv.total_amount for inv in invoices)
    total_collected = sum(
        inv.total_paid if inv.total_paid > 0 else (inv.total_amount if inv.status == 'paid' else 0)
        for inv in invoices
    )
    outstanding = sum(inv.balance_due for inv in invoices if inv.status != 'paid')

    total_expenses = Expense.objects.filter(user=user).aggregate(
        total=Sum('amount')
    )['total'] or 0

    paid_count = sum(1 for inv in invoices if inv.status == 'paid')
    overdue_count = sum(1 for inv in invoices if inv.status == 'overdue')
    unread_alerts = Alert.objects.filter(user=user, is_read=False).count()

    return Response({
        'total_billed': float(total_billed),
        'total_collected': float(total_collected),
        'outstanding': float(outstanding),
        'total_expenses': float(total_expenses),
        'paid_invoices': paid_count,
        'overdue_invoices': overdue_count,
        'unread_alerts': unread_alerts,
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def dashboard_monthly(request):
    """Monthly breakdown of collected revenue, invoiced, and expenses for charts."""
    user = request.user
    from collections import defaultdict
    from payments.models import Payment

    monthly_expenses = (
        Expense.objects.filter(user=user)
        .annotate(month=TruncMonth('expense_date'))
        .values('month')
        .annotate(total=Sum('amount'))
        .order_by('month')
    )

    expense_list = [
        {'month': r['month'].strftime('%Y-%m'), 'total': float(r['total'])}
        for r in monthly_expenses
    ]

    by_month = defaultdict(lambda: {'collected': 0.0, 'expenses': 0.0, 'invoiced': 0.0})
    for row in expense_list:
        by_month[row['month']]['expenses'] = row['total']

    monthly_payments = (
        Payment.objects.filter(user=user)
        .annotate(month=TruncMonth('payment_date'))
        .values('month')
        .annotate(total=Sum('amount'))
        .order_by('month')
    )
    for r in monthly_payments:
        m = r['month'].strftime('%Y-%m')
        by_month[m]['collected'] += float(r['total'])

    invoices = Invoice.objects.filter(user=user).prefetch_related('items', 'payments')
    for inv in invoices:
        m_inv = inv.issue_date.strftime('%Y-%m')
        by_month[m_inv]['invoiced'] += float(inv.total_amount)
        # Fallback if invoice is marked paid without a Payment record
        if inv.status == 'paid' and inv.total_paid == 0:
            paid_dt = inv.paid_date or inv.issue_date
            by_month[paid_dt.strftime('%Y-%m')]['collected'] += float(inv.total_amount)

    combined = [
        {
            'month': m,
            'collected': round(vals['collected'], 2),
            'expenses': round(vals['expenses'], 2),
            'invoiced': round(vals['invoiced'], 2),
        }
        for m, vals in sorted(by_month.items())
    ]

    return Response({
        'expenses': expense_list,
        'monthly': combined,
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def dashboard_by_category(request):
    """Expense totals grouped by category (for a pie/donut chart)."""
    user = request.user
    data = (
        Expense.objects.filter(user=user)
        .values('category')
        .annotate(total=Sum('amount'))
        .order_by('-total')
    )
    return Response([
        {'category': r['category'], 'total': float(r['total'])}
        for r in data
    ])


# ─── Forecast ────────────────────────────────────────────────────────────────

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def forecast_latest(request):
    """Return the most recent forecast for the user, regenerating if missing or dated before today."""
    from datetime import date
    today_iso = date.today().isoformat()
    forecast = (
        Forecast.objects.filter(user=request.user)
        .order_by('-generated_at')
        .first()
    )
    is_stale = (
        not forecast
        or not forecast.data
        or forecast.data[0].get('date') != today_iso
    )
    if is_stale:
        horizon = forecast.horizon_days if forecast else 60
        generate_forecast_for_user(request.user.id, horizon_days=horizon)
        forecast = (
            Forecast.objects.filter(user=request.user)
            .order_by('-generated_at')
            .first()
        )
    if not forecast:
        return Response(
            {'detail': 'No forecast yet. POST to /api/forecast/refresh/ to generate one.'},
            status=status.HTTP_404_NOT_FOUND
        )
    return Response(ForecastSerializer(forecast).data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def forecast_refresh(request):
    """Regenerate the forecast synchronously and return the latest result."""
    horizon = int(request.data.get('horizon_days', 60))
    generate_forecast_for_user(request.user.id, horizon_days=horizon)
    forecast = (
        Forecast.objects.filter(user=request.user)
        .order_by('-generated_at')
        .first()
    )
    if forecast:
        return Response(ForecastSerializer(forecast).data, status=status.HTTP_200_OK)
    return Response({'detail': 'Forecast could not be generated.'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# ─── Alerts ──────────────────────────────────────────────────────────────────

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def alert_list(request):
    alerts = Alert.objects.filter(user=request.user).order_by('-created_at')[:50]
    return Response(AlertSerializer(alerts, many=True).data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def alert_read(request, pk):
    try:
        alert = Alert.objects.get(id=pk, user=request.user)
    except Alert.DoesNotExist:
        return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
    alert.is_read = True
    alert.save(update_fields=['is_read'])
    return Response({'detail': 'Marked as read.'})
