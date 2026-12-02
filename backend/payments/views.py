from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.shortcuts import get_object_or_404

from .models import Payment
from .serializer import PaymentSerializer
from invoices.models import Invoice


@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def payment_list(request):

    if request.method == 'GET':
        payments = Payment.objects.filter(user=request.user)
        serializer = PaymentSerializer(payments, many=True)
        return Response(serializer.data)

    elif request.method == 'POST':
        serializer = PaymentSerializer(
            data=request.data
        )

        if serializer.is_valid():
            invoice = serializer.validated_data['invoice']

            if invoice.user != request.user:
                return Response(
                    {"error": "You cannot record payment for another user's invoice."},
                    status=403
                )

            serializer.save(user=request.user)
            try:
                from invoices.views import _safe_refresh_forecast
                _safe_refresh_forecast(request.user.id)
            except Exception:
                pass
            return Response(serializer.data, status=201)

        return Response(serializer.errors, status=400)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@permission_classes([IsAuthenticated])
def payment_detail(request, pk):

    payment = get_object_or_404(
        Payment,
        id=pk,
        user=request.user
    )

    if request.method == 'GET':
        serializer = PaymentSerializer(payment)
        return Response(serializer.data)

    elif request.method == 'PUT':
        serializer = PaymentSerializer(payment, data=request.data)

        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)

        return Response(serializer.errors, status=400)

    elif request.method == 'PATCH':
        serializer = PaymentSerializer(
            payment,
            data=request.data,
            partial=True
        )

        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)

        return Response(serializer.errors, status=400)

    elif request.method == 'DELETE':
        payment.delete()
        return Response(status=204)


   
