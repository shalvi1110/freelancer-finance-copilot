from django.urls import path
from .views import (
    dashboard_summary, dashboard_monthly, dashboard_by_category,
    forecast_latest, forecast_refresh,
    alert_list, alert_read,
)

urlpatterns = [
    # Dashboard
    path('dashboard/summary/', dashboard_summary, name='dashboard-summary'),
    path('dashboard/monthly/', dashboard_monthly, name='dashboard-monthly'),
    path('dashboard/by-category/', dashboard_by_category, name='dashboard-by-category'),
    # Forecast
    path('forecast/', forecast_latest, name='forecast-latest'),
    path('forecast/refresh/', forecast_refresh, name='forecast-refresh'),
    # Alerts
    path('alerts/', alert_list, name='alert-list'),
    path('alerts/<int:pk>/read/', alert_read, name='alert-read'),
]
