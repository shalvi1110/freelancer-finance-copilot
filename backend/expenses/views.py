from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from .models import Expense
from .serializer import ExpenseSerializer
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.decorators import parser_classes
from .ocr import extract_receipt_data
from .models import ReceiptScan
from datetime import datetime
import csv
from django.http import HttpResponse


def _safe_refresh_forecast(user_id):
    """Regenerate cash-flow forecast synchronously when expenses change."""
    try:
        from insights.tasks import generate_forecast_for_user
        generate_forecast_for_user(user_id)
    except Exception:
        pass



@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def expense_list(request):

    if request.method == 'GET':
        expenses = Expense.objects.filter(user=request.user)
        serializer = ExpenseSerializer(expenses, many=True)

        return Response(serializer.data)

    elif request.method == 'POST':
        serializer = ExpenseSerializer(data=request.data)

        if serializer.is_valid():
            serializer.save(user=request.user)
            _safe_refresh_forecast(request.user.id)

            return Response(
                serializer.data,
                status=status.HTTP_201_CREATED
            )

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )

@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@permission_classes([IsAuthenticated])
def expense_detail(request, pk):

    expense = Expense.objects.filter(
        user=request.user,
        id=pk
    ).first()

    if expense is None:
        return Response(
            {"error": "Expense not found"},
            status=status.HTTP_404_NOT_FOUND
        )

    if request.method == 'GET':
        serializer = ExpenseSerializer(expense)
        return Response(serializer.data)

    elif request.method in ['PUT', 'PATCH']:
        old_category = expense.category
        serializer = ExpenseSerializer(
            expense,
            data=request.data,
            partial=(request.method == 'PATCH')
        )

        if serializer.is_valid():
            new_category = serializer.validated_data.get('category', old_category)
            user_corrected = new_category != old_category
            instance = serializer.save(
                user=request.user,
                user_corrected=user_corrected
            )
            _safe_refresh_forecast(request.user.id)

            return Response(ExpenseSerializer(instance).data)

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )

    elif request.method == 'DELETE':
        expense.delete()
        _safe_refresh_forecast(request.user.id)

        return Response(
            {"message": "Expense deleted successfully"},
            status=status.HTTP_204_NO_CONTENT
        )


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def export_expenses_csv(request):
    """Download all expenses as a CSV file."""
    expenses = Expense.objects.filter(user=request.user).order_by('-expense_date')

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="expenses.csv"'

    writer = csv.writer(response)
    writer.writerow(['ID', 'Title', 'Amount', 'Category', 'Date', 'Vendor', 'Description', 'Source'])

    for exp in expenses:
        writer.writerow([
            exp.id, exp.title, exp.amount, exp.category,
            exp.expense_date, exp.vendor, exp.description, exp.source,
        ])

    return response


from rest_framework.decorators import api_view, permission_classes, parser_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.response import Response
from rest_framework import status

from .ocr import extract_receipt_data
from .models import ReceiptScan


@api_view(['POST'])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser, FormParser])
def scan_receipt(request):

    receipt = request.FILES.get('receipt')

    if not receipt:
        return Response(
            {"error": "No receipt image uploaded"},
            status=status.HTTP_400_BAD_REQUEST
        )

    extracted_data = extract_receipt_data(receipt)

    # Convert extracted date string into Python date
    extracted_date = extracted_data['date']

    if extracted_date:
        try:
            extracted_date = datetime.strptime(
                extracted_date, "%d/%m/%Y"
            ).date()
        except ValueError:
            extracted_date = None

    # Save OCR results in database
    scan = ReceiptScan.objects.create(
        user=request.user,
        extracted_vendor=extracted_data['vendor'],
        extracted_date=extracted_date,
        extracted_amount=extracted_data['amount'],
        raw_text=extracted_data['raw_text']
    )

    return Response({
        "message": "Receipt scanned successfully",
        "scan_id": scan.id,
        "extracted_data": extracted_data
    }, status=status.HTTP_201_CREATED)