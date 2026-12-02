from django.contrib import admin
from .models import Forecast, Alert

@admin.register(Forecast)
class ForecastAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'generated_at', 'horizon_days', 'shortfall_expected']

@admin.register(Alert)
class AlertAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'type', 'is_read', 'created_at']
    list_filter = ['type', 'is_read']
