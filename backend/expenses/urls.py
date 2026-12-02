from django.urls import path
from .views import expense_list, expense_detail, scan_receipt, export_expenses_csv

urlpatterns = [
    path('', expense_list, name='expense_list'),
    path('<int:pk>/', expense_detail, name='expense_detail'),
    path('scan-receipt/', scan_receipt, name='scan_receipt'),
    path('export/csv/', export_expenses_csv, name='expense_export_csv'),
]