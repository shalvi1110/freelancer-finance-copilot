from django.db import models
from django.conf import settings



class Client(models.Model):

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='clients'
    )

    name = models.CharField(max_length=100)

    company_name = models.CharField(
        max_length=150,
        blank=True
    )

    email = models.EmailField(
        blank=True
    )

    phone = models.CharField(
        max_length=20,
        blank=True
    )

    address = models.TextField(
        blank=True
    )

    notes = models.TextField(
        blank=True
    )

    gstin = models.CharField(
        max_length=20,
        blank=True,
        null=True
    )

    # Updated when invoices are paid
    avg_delay_days = models.FloatField(default=0.0)
    late_ratio = models.FloatField(default=0.0)
    invoices_paid_count = models.IntegerField(default=0)

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    def __str__(self):
        return self.name
