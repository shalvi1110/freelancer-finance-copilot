from django.db import models
from django.conf import settings


class ChatQueryLog(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='chat_logs'
    )

    question = models.TextField()
    structured_filter = models.JSONField(null=True, blank=True)
    was_valid = models.BooleanField(default=False)
    answer = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"ChatQuery by {self.user}: {self.question[:50]}"


class UsageCounter(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='usage_counters'
    )

    # First day of the month
    month = models.DateField()

    ocr_scans = models.IntegerField(default=0)
    chat_queries = models.IntegerField(default=0)

    class Meta:
        unique_together = [('user', 'month')]

    def __str__(self):
        return f"Usage for {self.user} - {self.month}"
