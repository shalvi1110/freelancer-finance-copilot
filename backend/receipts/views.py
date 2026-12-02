from rest_framework.decorators import api_view, permission_classes, parser_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404

from .models import Receipt
from .serializers import ReceiptSerializer
from .tasks import process_receipt_ocr


@api_view(['POST'])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser, FormParser])
def upload_receipt(request):
    """Upload a receipt image; run OCR (async if Celery/Redis available, else sync) and return 202."""
    file = request.FILES.get('file')
    if not file:
        return Response(
            {'error': 'No file uploaded.'},
            status=status.HTTP_400_BAD_REQUEST
        )

    # Basic validation
    allowed = ['image/jpeg', 'image/png', 'image/webp', 'application/pdf']
    if file.content_type not in allowed:
        return Response(
            {'error': 'Unsupported file type. Upload JPEG, PNG, WebP or PDF.'},
            status=status.HTTP_400_BAD_REQUEST
        )

    if file.size > 10 * 1024 * 1024:  # 10 MB
        return Response(
            {'error': 'File too large. Max 10 MB.'},
            status=status.HTTP_400_BAD_REQUEST
        )

    receipt = Receipt.objects.create(user=request.user, file=file)

    async_dispatched = False
    try:
        process_receipt_ocr.delay(receipt.id)
        async_dispatched = True
    except Exception:
        pass  # Celery/Redis not running — fall back to sync below

    if not async_dispatched:
        # Synchronous inline OCR (runs in the HTTP request cycle)
        try:
            process_receipt_ocr(receipt.id)
        except Exception as exc:
            # OCR failed hard; model already marked status='failed' inside the task
            pass
        receipt.refresh_from_db()

    return Response(
        ReceiptSerializer(receipt).data,
        status=status.HTTP_202_ACCEPTED
    )


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def receipt_detail(request, pk):
    """Poll this endpoint every 2 s until status != processing."""
    receipt = get_object_or_404(Receipt, id=pk, user=request.user)
    return Response(ReceiptSerializer(receipt).data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def receipt_list(request):
    receipts = Receipt.objects.filter(user=request.user).order_by('-created_at')
    return Response(ReceiptSerializer(receipts, many=True).data)
