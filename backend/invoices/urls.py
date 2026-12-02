from django.urls import path
from .views import invoice_list, invoice_detail, invoice_mark_paid

urlpatterns = [
    path('', invoice_list, name='invoice-list'),
    path('<int:pk>/', invoice_detail, name='invoice-detail'),
    path('<int:pk>/mark-paid/', invoice_mark_paid, name='invoice-mark-paid'),
]