
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from django.shortcuts import get_object_or_404
from django.db import transaction
from datetime import date, datetime

from .models import Invoice
from .serializer import InvoiceSerializer
from .tasks import score_invoice_risk
from payments.models import Payment


def _safe_score(invoice_id):
    """Score invoice risk synchronously so predictions appear immediately."""
    try:
        score_invoice_risk(invoice_id)
    except Exception:
        pass


def _safe_refresh_forecast(user_id):
    """Regenerate cash-flow forecast synchronously when invoices/payments change."""
    try:
        from insights.tasks import generate_forecast_for_user
        generate_forecast_for_user(user_id)
    except Exception:
        pass


def _sync_paid_invoice(invoice, user):
    """
    Keep Payment rows, paid_date, and client stats consistent with invoice.status.
    - When status == 'paid': ensure paid_date and a covering Payment exist.
    - When status != 'paid': clear paid_date and remove prior Payments so balance_due == total_amount.
    """
    if invoice.status == 'paid':
        if not invoice.paid_date:
            invoice.paid_date = date.today()
            invoice.save(update_fields=['paid_date'])

        outstanding_amount = invoice.balance_due
        if outstanding_amount > 0:
            Payment.objects.create(
                user=user,
                invoice=invoice,
                amount=outstanding_amount,
                payment_date=invoice.paid_date,
                payment_method='upi',
                notes='Payment recorded automatically when invoice status was set to paid.',
            )
    else:
        if invoice.paid_date is not None:
            invoice.paid_date = None
            invoice.save(update_fields=['paid_date'])
        if invoice.payments.exists():
            invoice.payments.all().delete()

    _update_client_stats(invoice)


@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def invoice_list(request):

    if request.method == 'GET':
        invoices = (
            Invoice.objects.filter(user=request.user)
            .select_related('client')
            .prefetch_related('items', 'payments')
        )
        serializer = InvoiceSerializer(invoices, many=True)
        return Response(serializer.data)

    serializer = InvoiceSerializer(
        data=request.data,
        context={'request': request}
    )

    if serializer.is_valid():
        invoice = serializer.save(user=request.user)
        _sync_paid_invoice(invoice, request.user)
        _safe_score(invoice.id)
        _safe_refresh_forecast(request.user.id)
        invoice.refresh_from_db()
        return Response(InvoiceSerializer(invoice).data, status=201)

    return Response(serializer.errors, status=400)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@permission_classes([IsAuthenticated])
def invoice_detail(request, pk):

    invoice = get_object_or_404(
        Invoice.objects.filter(user=request.user)
        .prefetch_related('items', 'payments'),
        id=pk
    )

    if request.method == 'GET':
        return Response(InvoiceSerializer(invoice).data)

    elif request.method == 'PUT':
        serializer = InvoiceSerializer(
            invoice,
            data=request.data,
            context={'request': request}
        )

        if serializer.is_valid():
            invoice = serializer.save()
            _sync_paid_invoice(invoice, request.user)
            _safe_score(invoice.id)
            _safe_refresh_forecast(request.user.id)
            invoice.refresh_from_db()
            return Response(InvoiceSerializer(invoice).data)

        return Response(serializer.errors, status=400)

    elif request.method == 'PATCH':
        serializer = InvoiceSerializer(
            invoice,
            data=request.data,
            partial=True,
            context={'request': request}
        )

        if serializer.is_valid():
            invoice = serializer.save()
            _sync_paid_invoice(invoice, request.user)
            _safe_score(invoice.id)
            _safe_refresh_forecast(request.user.id)
            invoice.refresh_from_db()
            return Response(InvoiceSerializer(invoice).data)

        return Response(serializer.errors, status=400)

    elif request.method == 'DELETE':
        invoice.delete()
        _safe_refresh_forecast(request.user.id)
        return Response(status=204)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def invoice_mark_paid(request, pk):
    """
    Mark an invoice as paid and create its payment record.
    POST /api/invoices/{id}/mark-paid/
    Optional body:
    {
        "paid_date": "YYYY-MM-DD",
        "payment_method": "upi",
        "transaction_reference": ""
    }
    """

    with transaction.atomic():

        invoice = get_object_or_404(
            Invoice.objects.select_for_update()
            .filter(user=request.user)
            .prefetch_related('items', 'payments'),
            id=pk
        )

        if invoice.status == 'paid':
            return Response(
                {'detail': 'Invoice is already marked as paid.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        paid_date_str = (
            request.data.get('paid_date')
            or date.today().isoformat()
        )

        try:
            paid_date = datetime.strptime(
                paid_date_str, '%Y-%m-%d'
            ).date()
        except ValueError:
            return Response(
                {'error': 'Invalid paid_date. Use YYYY-MM-DD.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        outstanding_amount = invoice.balance_due

        if outstanding_amount <= 0:
            return Response(
                {'error': 'Invoice has no outstanding balance.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        payment_method = request.data.get('payment_method', 'upi')

        valid_methods = dict(Payment.PAYMENT_METHODS)

        if payment_method not in valid_methods:
            return Response(
                {'error': 'Invalid payment method.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        Payment.objects.create(
            user=request.user,
            invoice=invoice,
            amount=outstanding_amount,
            payment_date=paid_date,
            payment_method=payment_method,
            transaction_reference=request.data.get(
                'transaction_reference', ''
            ),
            notes='Payment recorded when invoice was marked as paid.'
        )

        invoice.status = 'paid'
        invoice.paid_date = paid_date
        invoice.save(update_fields=['status', 'paid_date'])

        _update_client_stats(invoice)

        _safe_score(invoice.id)
        _safe_refresh_forecast(request.user.id)

    invoice.refresh_from_db()

    return Response(InvoiceSerializer(invoice).data)


def _update_client_stats(paid_invoice):
    """Recalculate client payment statistics."""

    from invoices.models import Invoice as Inv

    client = paid_invoice.client

    paid_invoices = Inv.objects.filter(
        client=client,
        status='paid',
        paid_date__isnull=False,
    )

    count = paid_invoices.count()

    if count == 0:
        client.avg_delay_days = 0.0
        client.late_ratio = 0.0
        client.invoices_paid_count = 0
        client.save(
            update_fields=[
                'avg_delay_days',
                'late_ratio',
                'invoices_paid_count'
            ]
        )
        return

    delays = []
    late_count = 0

    for inv in paid_invoices:
        delay = (inv.paid_date - inv.due_date).days
        delays.append(max(delay, 0))

        if delay > 0:
            late_count += 1

    client.avg_delay_days = sum(delays) / count
    client.late_ratio = late_count / count
    client.invoices_paid_count = count

    client.save(
        update_fields=[
            'avg_delay_days',
            'late_ratio',
            'invoices_paid_count'
        ]
    )
