from django.contrib import admin
from .models import ChatQueryLog, UsageCounter

@admin.register(ChatQueryLog)
class ChatQueryLogAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'question', 'was_valid', 'created_at']
    list_filter = ['was_valid']

@admin.register(UsageCounter)
class UsageCounterAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'month', 'ocr_scans', 'chat_queries']
