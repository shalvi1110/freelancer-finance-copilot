from rest_framework import serializers
from .models import Forecast, Alert


class ForecastSerializer(serializers.ModelSerializer):
    class Meta:
        model = Forecast
        fields = [
            'id', 'generated_at', 'horizon_days', 'data',
            'shortfall_expected', 'min_balance', 'min_balance_date',
        ]


class AlertSerializer(serializers.ModelSerializer):
    class Meta:
        model = Alert
        fields = ['id', 'type', 'message', 'invoice', 'is_read', 'created_at']
