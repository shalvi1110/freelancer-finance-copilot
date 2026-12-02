from django.urls import path
from .views import payment_list, payment_detail

urlpatterns = [
    path('', payment_list, name='payment-list'),
    path('<int:pk>/', payment_detail, name='payment-detail'),
]