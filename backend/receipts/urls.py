from django.urls import path
from .views import upload_receipt, receipt_detail, receipt_list

urlpatterns = [
    path('', receipt_list, name='receipt-list'),
    path('upload/', upload_receipt, name='receipt-upload'),
    path('<int:pk>/', receipt_detail, name='receipt-detail'),
]
