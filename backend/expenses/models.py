from django.db import models
from django.conf import settings


class Expense(models.Model):

    CATEGORY_CHOICES = [
        ('software', 'Software'),
        ('equipment', 'Equipment'),
        ('travel', 'Travel'),
        ('food', 'Food'),
        ('utilities', 'Utilities'),
        ('marketing', 'Marketing'),
        ('office_supplies', 'Office Supplies'),
        ('other', 'Other'),
    ]

    SOURCE_CHOICES = [
        ('manual', 'Manual'),
        ('ocr', 'OCR'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='expenses'
    )

    title = models.CharField(max_length=255)

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )

    category = models.CharField(
        max_length=50,
        choices=CATEGORY_CHOICES
    )

    expense_date = models.DateField()

    vendor = models.CharField(
        max_length=255,
        blank=True
    )

    description = models.TextField(
        blank=True
    )

    source = models.CharField(
        max_length=10,
        choices=SOURCE_CHOICES,
        default='manual'
    )

    category_confidence = models.FloatField(null=True, blank=True)

    # True when the user manually changed the suggested category
    # This row becomes training data for the ML categorizer
    user_corrected = models.BooleanField(default=False)

    # Optional link to the receipt that generated this expense
    receipt = models.OneToOneField(
        'receipts.Receipt',
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='expense'
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.title} - {self.amount}"

class ReceiptScan(models.Model):

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='receipt_scans'
    )

    # Original OCR predictions
    extracted_vendor = models.CharField(max_length=255, blank=True, null=True)
    extracted_date = models.DateField(blank=True, null=True)
    extracted_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        blank=True,
        null=True
    )

    raw_text = models.TextField(blank=True)

    # User-corrected values
    corrected_vendor = models.CharField(max_length=255, blank=True, null=True)
    corrected_date = models.DateField(blank=True, null=True)
    corrected_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        blank=True,
        null=True
    )

    was_corrected = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Receipt Scan - {self.user}"