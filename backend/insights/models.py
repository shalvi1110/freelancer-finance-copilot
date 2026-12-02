from django.db import models
from django.conf import settings
from invoices.models import Invoice


class Forecast(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='forecasts'
    )

    generated_at = models.DateTimeField(auto_now_add=True)
    horizon_days = models.IntegerField(default=60)

    # Daily projected inflow, outflow, balance
    data = models.JSONField(default=list)

    shortfall_expected = models.BooleanField(default=False)
    min_balance = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    min_balance_date = models.DateField(null=True, blank=True)

    def __str__(self):
        return f"Forecast for {self.user} at {self.generated_at}"


class Alert(models.Model):

    TYPE_CHOICES = [
        ('invoice_due', 'Invoice Due'),
        ('invoice_overdue', 'Invoice Overdue'),
        ('shortfall', 'Shortfall'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='alerts'
    )

    type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    message = models.TextField()

    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.CASCADE,
        null=True, blank=True,
        related_name='alerts'
    )

    is_read = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Alert({self.type}) for {self.user}"
