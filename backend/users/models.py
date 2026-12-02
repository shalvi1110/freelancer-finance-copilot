from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):

    PLAN_CHOICES = [
        ('free', 'Free'),
        ('pro', 'Pro'),
    ]

    business_name = models.CharField(
        max_length=255,
        blank=True
    )

    currency = models.CharField(
        max_length=3,
        default="INR"
    )

    opening_balance = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    plan = models.CharField(
        max_length=10,
        choices=PLAN_CHOICES,
        default='free'
    )
